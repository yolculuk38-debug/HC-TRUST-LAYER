"""Local-only HC:// Public Validator record_id lookup MVP."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from hc_trust.record_selection import ALLOWED_RECORD_DIRS, is_generated_artifact_file

ROOT = Path(__file__).resolve().parents[2]
ALLOWED_RECORD_DIRECTORIES: tuple[Path, ...] = tuple(
    Path("records") / name for name in ALLOWED_RECORD_DIRS
)
ALLOWED_RECORD_PATTERNS: tuple[str, ...] = tuple(
    f"{directory.as_posix()}/**/*.json" for directory in ALLOWED_RECORD_DIRECTORIES
)
RESULT_FIELD_CONTRACT: tuple[str, ...] = (
    "record_id",
    "status",
    "found",
    "source_path",
    "advisory_only",
    "public_safe",
    "truth_guarantee",
    "human_review_required",
    "warnings",
    "errors",
    "checked_paths",
    "schema_validation",
    "hash_validation",
    "validation_summary",
)
ALLOWED_LOOKUP_STATUSES: frozenset[str] = frozenset(
    {"found", "not_found", "duplicate_record_id", "invalid_record_id", "lookup_error"}
)
ALLOWED_VALIDATION_STATUSES: frozenset[str] = frozenset({"pass", "fail", "not_checked"})
SAFETY_MARKERS: dict[str, bool] = {
    "advisory_only": True,
    "public_safe": True,
    "truth_guarantee": False,
    "human_review_required": True,
}
_VALID_RECORD_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9:_-]{0,199}$")


def _validation_result(status: str = "not_checked", errors: list[str] | None = None) -> dict[str, Any]:
    if status not in ALLOWED_VALIDATION_STATUSES:
        raise ValueError(f"Unsupported validation status: {status}")
    return {"status": status, "errors": list(errors or [])}


def _checked_paths() -> list[str]:
    return list(ALLOWED_RECORD_PATTERNS)


def _base_result(record_id: str, status: str, found: bool) -> dict[str, Any]:
    if status not in ALLOWED_LOOKUP_STATUSES:
        raise ValueError(f"Unsupported lookup status: {status}")
    result = {
        "record_id": record_id,
        "status": status,
        "found": found,
        "source_path": None,
        **SAFETY_MARKERS,
        "warnings": [],
        "errors": [],
        "checked_paths": _checked_paths(),
        "schema_validation": _validation_result(),
        "hash_validation": _validation_result(),
        "validation_summary": {
            "schema_passed": False,
            "hash_passed": False,
            "canonical_record_checked": False,
        },
    }
    if tuple(result) != RESULT_FIELD_CONTRACT:
        raise RuntimeError("Public Validator lookup result contract changed unexpectedly.")
    return result


def _is_valid_record_id(record_id: object) -> bool:
    if not isinstance(record_id, str):
        return False
    if record_id != record_id.strip():
        return False
    if "://" in record_id:
        return False
    return bool(_VALID_RECORD_ID.fullmatch(record_id))


def _relative_path(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _is_allowed_lookup_source(path: Path) -> bool:
    if path.is_absolute() or ".." in path.parts or path.suffix != ".json":
        return False
    return not is_generated_artifact_file(path) and any(
        path.is_relative_to(directory) for directory in ALLOWED_RECORD_DIRECTORIES
    )


def _iter_allowed_json_paths(root: Path) -> list[Path]:
    resolved_root = root.resolve()
    paths: list[Path] = []
    for relative_directory in ALLOWED_RECORD_DIRECTORIES:
        declared_directory = resolved_root / relative_directory
        directory = declared_directory.resolve()
        if directory != declared_directory:
            continue
        try:
            directory.relative_to(resolved_root)
        except ValueError:
            continue
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*.json"), key=lambda candidate: candidate.as_posix()):
            resolved_path = path.resolve()
            try:
                resolved_path.relative_to(directory)
                resolved_path.relative_to(resolved_root)
            except ValueError:
                continue
            if (
                not _is_allowed_lookup_source(path.relative_to(resolved_root))
                or not _is_allowed_lookup_source(resolved_path.relative_to(resolved_root))
            ):
                continue
            if resolved_path.is_file():
                paths.append(resolved_path)
    return paths


def _check_schema_validation(payload: dict[str, Any], root: Path) -> dict[str, Any]:
    try:
        from hc_trust.verification import check_record_payload_schema
    except ImportError as exc:
        return _validation_result("not_checked", [f"Existing schema validator is unavailable: {exc.__class__.__name__}."])

    schema_path = root / "schema" / "record-v1.schema.json"
    if not schema_path.is_file():
        return _validation_result("not_checked", ["Existing canonical record schema was not found at schema/record-v1.schema.json."])

    try:
        status, messages = check_record_payload_schema(payload, schema_path)
    except Exception as exc:  # pragma: no cover - defensive wrapper around existing helper
        return _validation_result("not_checked", [f"Existing schema validator could not be safely reused: {exc.__class__.__name__}."])

    if status == "fail":
        messages = ["SCHEMA VALIDATION FAILED: " + "; ".join(messages)]
    return _validation_result(status, messages)


def _check_hash_validation(payload: dict[str, Any], record_path: Path) -> dict[str, Any]:
    try:
        from hc_trust.verification import verify_record_payload_hash
    except ImportError as exc:
        return _validation_result(
            "not_checked",
            [f"Existing content hash verifier is unavailable: {exc.__class__.__name__}."],
        )

    try:
        passed, message = verify_record_payload_hash(payload, record_path)
    except Exception as exc:  # pragma: no cover - defensive wrapper around existing helper
        return _validation_result("not_checked", [f"Existing content hash verifier could not be safely reused: {exc.__class__.__name__}."])

    if passed:
        return _validation_result("pass")
    return _validation_result("fail", [message])


def _apply_validation_signals(
    result: dict[str, Any], payload: dict[str, Any], record_path: Path, root: Path
) -> None:
    schema_validation = _check_schema_validation(payload, root)
    hash_validation = _check_hash_validation(payload, record_path)

    result["schema_validation"] = schema_validation
    result["hash_validation"] = hash_validation
    result["validation_summary"] = {
        "schema_passed": schema_validation["status"] == "pass",
        "hash_passed": hash_validation["status"] == "pass",
        "canonical_record_checked": True,
    }

    for label, validation in (("schema", schema_validation), ("hash", hash_validation)):
        if validation["status"] == "fail":
            result["warnings"].append(f"Advisory {label} validation failed; human review remains required.")
            result["errors"].extend(validation["errors"])
        elif validation["status"] == "not_checked":
            result["warnings"].append(f"Advisory {label} validation was not checked; human review remains required.")
            result["warnings"].extend(validation["errors"])


def lookup_public_validator_record(record_id: str, *, root: Path | str = ROOT) -> dict[str, Any]:
    """Resolve a record_id against allowed local canonical record directories only.

    The result is deterministic, public-safe, and advisory-only. It is not a
    production API response, truth verification, QR authenticity proof, or
    signed payload verification. Schema/hash validation signals are advisory
    and require human review.
    """

    result, _ = inspect_public_validator_record(record_id, root=root)
    return result


def inspect_public_validator_record(
    record_id: str, *, root: Path | str = ROOT
) -> tuple[dict[str, Any], str | None]:
    """Return the public result and, on success, the hash of its checked record snapshot."""
    requested_record_id = record_id if isinstance(record_id, str) else ""
    if not _is_valid_record_id(record_id):
        result = _base_result(requested_record_id, "invalid_record_id", False)
        result["errors"].append("Invalid record_id. Provide a non-empty record_id, not a path, URL, or query.")
        return result, None

    resolved_root = Path(root).resolve()
    result = _base_result(record_id, "not_found", False)
    matches: list[tuple[Path, dict[str, Any]]] = []

    try:
        from hc_trust.canonicalization import CanonicalizationError, strict_json_load
    except ImportError as exc:
        result["status"] = "lookup_error"
        result["errors"].append(
            f"Strict canonical record parser is unavailable: {exc.__class__.__name__}."
        )
        return result, None

    try:
        for path in _iter_allowed_json_paths(resolved_root):
            try:
                with path.open(encoding="utf-8") as handle:
                    payload = strict_json_load(handle)
            except CanonicalizationError as exc:
                if exc.reason == "duplicate_json_property":
                    result["status"] = "lookup_error"
                    result["errors"].append(
                        f"Allowed record JSON contains duplicate properties at {_relative_path(resolved_root, path)}."
                    )
                    return result, None
                if path.stem == record_id:
                    result["status"] = "lookup_error"
                    result["errors"].append(
                        f"Allowed record JSON could not be loaded from {_relative_path(resolved_root, path)}: {exc.reason}."
                    )
                    return result, None
                continue
            except (OSError, UnicodeDecodeError) as exc:
                if path.stem == record_id:
                    result["status"] = "lookup_error"
                    result["errors"].append(
                        f"Allowed record JSON could not be loaded from {_relative_path(resolved_root, path)}: {exc.__class__.__name__}."
                    )
                    return result, None
                continue

            if not isinstance(payload, dict):
                continue
            if payload.get("record_id") == record_id:
                matches.append((path, payload))
    except OSError as exc:
        result["status"] = "lookup_error"
        result["errors"].append(f"Local lookup failed: {exc.__class__.__name__}.")
        return result, None

    if not matches:
        result["warnings"].append(
            "No matching record_id was found in allowed canonical record directories; demo fixtures and generated artifacts were not checked."
        )
        return result, None

    if len(matches) > 1:
        result["status"] = "duplicate_record_id"
        result["errors"].append("Duplicate record_id matches were found in allowed canonical record directories.")
        result["warnings"].extend(_relative_path(resolved_root, path) for path, _payload in matches)
        return result, None

    source_path, payload = matches[0]
    result["status"] = "found"
    result["found"] = True
    result["source_path"] = _relative_path(resolved_root, source_path)
    _apply_validation_signals(result, payload, source_path, resolved_root)
    result["warnings"].append(
        "Local MVP lookup only; schema/hash validation signals are advisory and do not provide truth verification, QR authenticity, or signed payload verification."
    )
    digest = payload.get("content_hash")
    if result["hash_validation"]["status"] == "pass" and isinstance(digest, str):
        return result, digest
    return result, None
