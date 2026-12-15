"""Legacy module exposing checksum-only export packages, not signatures."""

from __future__ import annotations

import hashlib
import json
import warnings
from typing import Any


EXPORT_CHECKSUM_PACKAGE_VERSION = "HC-EXPORT-CHECKSUM-V1"
CHECKSUM_PROFILE = "sha256-json-sort-keys-compact-v1"
SIGNED_EXPORT_PACKAGE_VERSION = EXPORT_CHECKSUM_PACKAGE_VERSION


def _normalized_json(value: dict[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def build_export_checksum_package(
    *,
    payload: dict[str, Any],
    signer_id_claim: str,
) -> dict[str, Any]:
    """Build a package checksum; the signer name is an unverified claim."""

    fields = {
        "export_package_version": EXPORT_CHECKSUM_PACKAGE_VERSION,
        "checksum_profile": CHECKSUM_PROFILE,
        "signer_id_claim": signer_id_claim,
        "payload": payload,
    }
    checksum = hashlib.sha256(_normalized_json(fields).encode("utf-8")).hexdigest()
    return {**fields, "checksum": checksum}


def verify_export_checksum_package(package: dict[str, Any]) -> dict[str, Any]:
    """Check package consistency without asserting a signature or signer identity."""

    if not isinstance(package, dict):
        return _result("NOT_CHECKED", ["invalid_package_structure"])

    expected_fields = {
        "export_package_version",
        "checksum_profile",
        "signer_id_claim",
        "payload",
        "checksum",
    }
    if set(package) != expected_fields:
        return _result("NOT_CHECKED", ["invalid_package_fields"])
    if package["export_package_version"] != EXPORT_CHECKSUM_PACKAGE_VERSION:
        return _result("NOT_CHECKED", ["unsupported_package_version"])
    if package["checksum_profile"] != CHECKSUM_PROFILE:
        return _result("NOT_CHECKED", ["unsupported_checksum_profile"])
    if not isinstance(package["signer_id_claim"], str) or not package["signer_id_claim"].strip():
        return _result("NOT_CHECKED", ["invalid_signer_id_claim"])
    if not isinstance(package["payload"], dict):
        return _result("NOT_CHECKED", ["invalid_payload"])
    if not isinstance(package["checksum"], str):
        return _result("NOT_CHECKED", ["invalid_checksum"])

    fields = {key: package[key] for key in expected_fields if key != "checksum"}
    try:
        expected_checksum = hashlib.sha256(
            _normalized_json(fields).encode("utf-8")
        ).hexdigest()
    except (TypeError, ValueError):
        return _result("NOT_CHECKED", ["invalid_payload"])

    if expected_checksum != package["checksum"]:
        return _result("CHECKSUM_MISMATCH", ["checksum_mismatch"])
    return _result("CHECKSUM_MATCH", [])


def build_signed_export_package(
    *,
    payload: dict[str, Any],
    signer_id: str,
) -> dict[str, Any]:
    """Deprecated compatibility name; creates a checksum-only package."""

    warnings.warn(
        "build_signed_export_package does not create a signature; "
        "use build_export_checksum_package",
        DeprecationWarning,
        stacklevel=2,
    )
    return build_export_checksum_package(payload=payload, signer_id_claim=signer_id)


def verify_signed_export_package(package: dict[str, Any]) -> dict[str, Any]:
    """Deprecated compatibility name; verifies a checksum only."""

    warnings.warn(
        "verify_signed_export_package does not verify a signature; "
        "use verify_export_checksum_package",
        DeprecationWarning,
        stacklevel=2,
    )
    return verify_export_checksum_package(package)


def _result(integrity_status: str, reasons: list[str]) -> dict[str, Any]:
    return {
        "export_package_version": EXPORT_CHECKSUM_PACKAGE_VERSION,
        "integrity_status": integrity_status,
        "checksum_valid": integrity_status == "CHECKSUM_MATCH",
        "signature_verified": False,
        "signer_identity_verified": False,
        "advisory_only": True,
        "truth_guarantee": False,
        "reasons": sorted(set(reasons)),
    }


__all__ = [
    "CHECKSUM_PROFILE",
    "EXPORT_CHECKSUM_PACKAGE_VERSION",
    "SIGNED_EXPORT_PACKAGE_VERSION",
    "build_export_checksum_package",
    "build_signed_export_package",
    "verify_export_checksum_package",
    "verify_signed_export_package",
]
