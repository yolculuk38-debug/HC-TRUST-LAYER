"""Local advisory bridge from QR payload content_hash to canonical record lookup.

This module intentionally stays local-only. It parses a QR payload, reuses the
existing Public Validator record_id lookup boundary, and compares the QR
payload content_hash with the matched local canonical record content_hash when
exactly one allowed record is found. It does not verify QR authenticity,
signatures, issuer authority, canonical URLs, or truth.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from hc_runtime.public_validator_lookup import ROOT, inspect_public_validator_record
from hc_runtime.qr_payload_parser import (
    INVALID_PAYLOAD,
    MALFORMED_PAYLOAD,
    SAFETY_MARKERS,
    VALID_PAYLOAD,
    parse_qr_payload,
)
from hc_trust.canonicalization import (
    CanonicalizationError,
    canonicalize_json,
    strict_json_loads,
)

ALLOWED_BRIDGE_STATUSES: tuple[str, ...] = (
    "bridge_match",
    "bridge_mismatch",
    "record_not_found",
    "duplicate_record_id",
    "invalid_payload",
    "malformed_payload",
    "bridge_not_checked",
)

RESULT_FIELD_CONTRACT: tuple[str, ...] = (
    "qr_payload_status",
    "record_lookup_status",
    "content_hash_match",
    "bridge_status",
    "warnings",
    "errors",
    "advisory_only",
    "public_safe",
    "truth_guarantee",
    "human_review_required",
)


def _base_result(
    qr_payload_status: str,
    bridge_status: str,
    *,
    record_lookup_status: str = "not_checked",
    content_hash_match: bool | None = None,
) -> dict[str, Any]:
    if bridge_status not in ALLOWED_BRIDGE_STATUSES:
        raise ValueError(f"Unsupported QR record bridge status: {bridge_status}")

    result: dict[str, Any] = {
        "qr_payload_status": qr_payload_status,
        "record_lookup_status": record_lookup_status,
        "content_hash_match": content_hash_match,
        "bridge_status": bridge_status,
        "warnings": [],
        "errors": [],
        **SAFETY_MARKERS,
    }
    if tuple(result) != RESULT_FIELD_CONTRACT:
        raise RuntimeError("QR record bridge result contract changed unexpectedly.")
    return result


def _load_payload_object(payload: str | dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    if isinstance(payload, dict):
        return dict(payload), None
    if not isinstance(payload, str):
        return None, "QR payload bridge input must be a JSON string or payload object."
    try:
        decoded = strict_json_loads(payload)
    except CanonicalizationError as exc:
        return None, f"QR payload is malformed JSON: {exc.reason}."
    if not isinstance(decoded, dict):
        return None, "QR payload JSON must be an object."
    return decoded, None


def _parser_input(payload: str | dict[str, Any]) -> tuple[str | None, str | None]:
    if isinstance(payload, str):
        return payload, None
    if type(payload) is not dict:
        return None, "QR payload bridge input must be a JSON string or payload object."
    try:
        return canonicalize_json(payload).decode("utf-8"), None
    except CanonicalizationError as exc:
        return None, f"QR payload object could not be canonicalized: {exc.reason}."


def _normalize_hash(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip().lower()
    return normalized or None


def check_qr_payload_record_bridge(
    payload_result_or_payload: str | dict[str, Any], *, repo_root: Path | str | None = None
) -> dict[str, Any]:
    """Check QR payload content_hash against one local canonical record match.

    The bridge accepts either a raw QR payload JSON string or a parsed payload
    object. It first uses the local QR payload parser. It only proceeds to the
    existing local Public Validator lookup path when the payload is parser-valid
    and contains a usable QR record_id and content_hash. Lookup remains limited
    to the existing allowed canonical record paths:
    recursive JSON paths under records/pending, records/verified,
    records/archived, and the legacy records/archive directory.

    The result is public-safe and advisory-only. A content_hash match does not
    prove QR authenticity, issuer authority, signature verification, canonical
    URL control, record truth, or production readiness.
    """

    result, _ = inspect_qr_record_bridge(payload_result_or_payload, repo_root=repo_root)
    return result


def inspect_qr_record_bridge(
    payload_result_or_payload: str | dict[str, Any], *, repo_root: Path | str | None = None
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Return the bridge result and the advisory lookup without a second scan."""
    parser_input, parser_input_error = _parser_input(payload_result_or_payload)
    if parser_input is None:
        result = _base_result(MALFORMED_PAYLOAD, "malformed_payload")
        result["errors"].append(parser_input_error or "QR payload input could not be parsed.")
        return result, None

    parser_result = parse_qr_payload(parser_input)
    qr_payload_status = parser_result["status"]

    payload, load_error = _load_payload_object(payload_result_or_payload)
    if qr_payload_status == MALFORMED_PAYLOAD or load_error is not None:
        result = _base_result(MALFORMED_PAYLOAD, "malformed_payload")
        result["warnings"].extend(parser_result["warnings"])
        result["errors"].extend(parser_result["errors"] or ([load_error] if load_error else []))
        return result, None

    assert payload is not None
    result = _base_result(qr_payload_status, "bridge_not_checked")
    result["warnings"].extend(parser_result["warnings"])
    result["errors"].extend(parser_result["errors"])

    if qr_payload_status != VALID_PAYLOAD:
        result["bridge_status"] = INVALID_PAYLOAD
        result["warnings"].append(
            "QR payload record bridge was not checked because the payload did not pass local advisory parser checks."
        )
        return result, None

    record_id = payload.get("record_id")
    content_hash = _normalize_hash(payload.get("content_hash"))
    if not isinstance(record_id, str) or not record_id.strip() or content_hash is None:
        result["bridge_status"] = INVALID_PAYLOAD
        result["warnings"].append(
            "QR payload record bridge was not checked because record_id or content_hash was missing or invalid."
        )
        return result, None

    resolved_root = Path(repo_root or ROOT).resolve()
    lookup_result, local_content_hash = inspect_public_validator_record(record_id, root=resolved_root)
    result["record_lookup_status"] = lookup_result["status"]

    if lookup_result["status"] == "not_found":
        result["bridge_status"] = "record_not_found"
        result["warnings"].append(
            "No matching record_id was found in allowed local canonical record directories; content_hash was not compared."
        )
        return result, None

    if lookup_result["status"] == "duplicate_record_id":
        result["bridge_status"] = "duplicate_record_id"
        result["warnings"].append(
            "Duplicate record_id matches were found in allowed local canonical record directories; content_hash was not compared."
        )
        result["errors"].append(
            "QR payload record bridge requires exactly one local canonical record match."
        )
        return result, None

    if lookup_result["status"] != "found":
        result["bridge_status"] = "bridge_not_checked"
        result["warnings"].append(
            "QR payload record bridge was not checked because local record lookup did not find exactly one allowed record."
        )
        result["errors"].extend(lookup_result.get("errors", []))
        return result, None

    hash_validation = lookup_result.get("hash_validation")
    if not isinstance(hash_validation, dict) or hash_validation.get("status") != "pass":
        result["bridge_status"] = "bridge_not_checked"
        result["warnings"].append(
            "QR payload record bridge was not checked because the matched canonical record content hash did not pass shared verification."
        )
        if isinstance(hash_validation, dict):
            result["errors"].extend(hash_validation.get("errors", []))
        return result, lookup_result

    if local_content_hash is None:
        result["bridge_status"] = "bridge_not_checked"
        result["errors"].append("Matched local record content_hash could not be checked.")
        return result, lookup_result

    result["content_hash_match"] = content_hash == local_content_hash
    if result["content_hash_match"]:
        result["bridge_status"] = "bridge_match"
        result["warnings"].append(
            "QR payload content_hash matches the local canonical record content_hash; this is advisory-only and does not prove QR authenticity, issuer authority, or truth."
        )
    else:
        result["bridge_status"] = "bridge_mismatch"
        result["warnings"].append(
            "QR payload content_hash does not match the local canonical record content_hash; human review remains required."
        )
        result["errors"].append("QR payload content_hash mismatch against matched local canonical record.")

    return result, lookup_result
