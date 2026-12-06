"""Version-dispatched local package verification and the legacy SHA-256 reader."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from functools import lru_cache
import hashlib
from importlib import resources
import json
from pathlib import Path, PurePosixPath
from typing import Any

from .package_io import bounded, regular

VERIFICATION_PACKAGE_HASH_CORE_VERSION = "HC-VERIFICATION-PACKAGE-HASH-CORE-V1"
VERIFICATION_PACKAGE_RESULT_VERSION = "HC-LOCAL-VERIFICATION-RESULT-V2"
VERIFICATION_PACKAGE_MANIFEST_SCHEMA_VERSION = "HC-LOCAL-VERIFICATION-MANIFEST-V1"
ISSUER_PROOF_REQUIRED_FIELDS = ("issuer", "statement")
TIMESTAMP_PROOF_REQUIRED_FIELDS = ("claimed_at", "subject_sha256")
WITNESS_PROOF_REQUIRED_FIELDS = ("witness_id", "statement", "subject_sha256")
ISSUER_PROOF_FIELDS = frozenset(ISSUER_PROOF_REQUIRED_FIELDS)
TIMESTAMP_PROOF_FIELDS = frozenset(TIMESTAMP_PROOF_REQUIRED_FIELDS)
WITNESS_PROOF_FIELDS = frozenset(WITNESS_PROOF_REQUIRED_FIELDS)


class VerificationPackageStatus:
    VERIFIED = "VERIFIED"
    UNVERIFIED = "UNVERIFIED"
    INTEGRITY_ONLY = "INTEGRITY_ONLY"
    INVALID = "INVALID"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class DuplicateJsonObjectKeyError(ValueError):
    """Raised when a JSON object repeats a member name."""


class NonStandardJsonConstantError(ValueError):
    """Raised for NaN and infinity tokens, which are outside standard JSON."""


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateJsonObjectKeyError(key)
        result[key] = value
    return result


def _reject_nonstandard_json_constant(value: str) -> None:
    raise NonStandardJsonConstantError(value)


@lru_cache(maxsize=1)
def _manifest_validator() -> Any:
    from jsonschema import Draft202012Validator

    schema_resource = resources.files("hc_trust").joinpath(
        "schemas", "verification-package-manifest-v1.schema.json"
    )
    schema = json.loads(
        schema_resource.read_text(encoding="utf-8"),
        object_pairs_hook=_unique_json_object,
        parse_constant=_reject_nonstandard_json_constant,
    )
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def _manifest_schema_errors(manifest: dict[str, Any]) -> list[Any]:
    return sorted(
        _manifest_validator().iter_errors(manifest),
        key=lambda error: tuple(str(part) for part in error.absolute_path),
    )


def _schema_error_location(error: Any) -> str:
    return ".".join(str(part) for part in error.absolute_path) or "root"


def _normalized_relative_package_path(value: Any) -> str | None:
    if not isinstance(value, str) or not value or "\\" in value or "\x00" in value:
        return None
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or value != path.as_posix():
        return None
    if any(part in {"", ".", ".."} for part in path.parts) or ":" in path.parts[0]:
        return None
    return path.as_posix()


def _contains_symlink_component(package_root: Path, relative_path: str) -> bool:
    current = package_root
    for part in PurePosixPath(relative_path).parts:
        current = current / part
        if current.is_symlink():
            return True
    return False


def verify_verification_package(package_path: str | Path, trusted_key: str | Path | None = None) -> dict[str, Any]:
    """Verify the supplied package against its profile and optional external trust anchor."""
    from .offline_package import verify

    return verify(package_path, trusted_key)


def _verify_v1(package_path, manifest, inventory_paths, root_fd):
    package_root = Path(package_path)

    def open_payload(path):
        return regular(path.relative_to(package_root), root=root_fd)

    manifest_path = package_root / "manifest.json"
    warnings: list[str] = []
    missing_evidence: list[str] = []
    conflicting_evidence: list[str] = []
    file_results: list[dict[str, Any]] = []
    issuer_proof = _issuer_proof_not_provided()
    timestamp_proof = _timestamp_proof_not_provided()
    witness_proof = _witness_proof_not_provided()

    package_root_resolved = package_root.resolve(strict=True)

    try:
        schema_errors = _manifest_schema_errors(manifest)
    except (OSError, ValueError, ImportError):
        conflicting_evidence.append("manifest_schema_unavailable")
        schema_errors = []
    for error in schema_errors:
        conflicting_evidence.append(
            f"manifest_schema_invalid:{_schema_error_location(error)}:{error.validator}"
        )

    files = manifest.get("files")
    if not isinstance(files, list):
        missing_evidence.append("manifest_files_list_missing")
        return _build_response(
            status=VerificationPackageStatus.INVALID,
            package_root=package_root,
            manifest_path=manifest_path,
            files=file_results,
            issuer_proof=issuer_proof,
            timestamp_proof=timestamp_proof,
            witness_proof=witness_proof,
            missing_evidence=missing_evidence,
            conflicting_evidence=conflicting_evidence,
            warnings=warnings,
            manifest=manifest,
        )

    seen_file_paths: set[str] = set()
    for entry in files:
        if not isinstance(entry, dict):
            continue
        relative_path = _normalized_relative_package_path(entry.get("path"))
        if relative_path is None:
            continue
        if relative_path in seen_file_paths:
            conflicting_evidence.append(f"manifest_file_path_duplicate:{relative_path}")
        seen_file_paths.add(relative_path)

    for entry in files:
        file_results.append(
            _verify_manifest_file_entry(
                package_root=package_root,
                package_root_resolved=package_root_resolved,
                entry=entry,
                read_digest=lambda path: _sha256_file(path, open_payload),
                missing_evidence=missing_evidence,
                conflicting_evidence=conflicting_evidence,
                warnings=warnings,
            )
        )

    issuer_proof = _verify_issuer_proof_entry(
        opener=open_payload,
        package_root=package_root,
        package_root_resolved=package_root_resolved,
        entry=manifest.get("issuer_proof"),
        missing_evidence=missing_evidence,
        conflicting_evidence=conflicting_evidence,
        warnings=warnings,
    )
    local_subject_sha256s = _collect_local_subject_sha256s(file_results)
    timestamp_proof = _verify_timestamp_proof_entry(
        opener=open_payload,
        package_root=package_root,
        package_root_resolved=package_root_resolved,
        entry=manifest.get("timestamp_proof"),
        local_subject_sha256s=local_subject_sha256s,
        missing_evidence=missing_evidence,
        conflicting_evidence=conflicting_evidence,
        warnings=warnings,
    )
    witness_proof = _verify_witness_proof_entry(
        opener=open_payload,
        package_root=package_root,
        package_root_resolved=package_root_resolved,
        entry=manifest.get("witness_proof"),
        local_subject_sha256s=local_subject_sha256s,
        missing_evidence=missing_evidence,
        conflicting_evidence=conflicting_evidence,
        warnings=warnings,
    )

    declared_paths = set(seen_file_paths)
    for proof_key in ("issuer_proof", "timestamp_proof", "witness_proof"):
        proof_ref = manifest.get(proof_key)
        if isinstance(proof_ref, dict):
            relative_path = _normalized_relative_package_path(proof_ref.get("path"))
            if relative_path is not None:
                if relative_path in declared_paths:
                    conflicting_evidence.append(f"manifest_file_path_duplicate:{relative_path}")
                declared_paths.add(relative_path)
    inventory = set(inventory_paths) - {"manifest.json"}
    for unlisted_path in sorted(inventory - declared_paths):
        conflicting_evidence.append(f"package_file_unlisted:{unlisted_path}")

    if conflicting_evidence or missing_evidence:
        status = VerificationPackageStatus.INVALID
    elif warnings or not files:
        status = VerificationPackageStatus.REVIEW_REQUIRED
    else:
        status = VerificationPackageStatus.INTEGRITY_ONLY

    return _build_response(
        status=status,
        package_root=package_root,
        manifest_path=manifest_path,
        files=file_results,
        issuer_proof=issuer_proof,
        timestamp_proof=timestamp_proof,
        witness_proof=witness_proof,
        missing_evidence=missing_evidence,
        conflicting_evidence=conflicting_evidence,
        warnings=warnings,
        manifest=manifest,
    )


def _verify_manifest_file_entry(
    *,
    package_root: Path,
    package_root_resolved: Path,
    entry: Any,
    missing_evidence: list[str],
    conflicting_evidence: list[str],
    warnings: list[str],
    read_digest: Callable[[Path], str],
) -> dict[str, Any]:
    if not isinstance(entry, dict):
        conflicting_evidence.append("manifest_file_entry_not_object")
        return {"path": None, "status": "INVALID", "reason": "entry_not_object"}

    relative_path = entry.get("path")
    if not isinstance(relative_path, str) or not relative_path.strip():
        missing_evidence.append("manifest_file_path_missing")
        return {"path": relative_path, "status": "INVALID", "reason": "path_missing"}

    normalized_path = _normalized_relative_package_path(relative_path)
    if normalized_path is None or normalized_path == "manifest.json":
        conflicting_evidence.append(f"unsafe_manifest_file_path:{relative_path}")
        return {"path": relative_path, "status": "INVALID", "reason": "unsafe_path"}

    relative_path = normalized_path

    if _contains_symlink_component(package_root, relative_path):
        conflicting_evidence.append(f"manifest_path_symlink_not_allowed:{relative_path}")
        return {"path": relative_path, "status": "INVALID", "reason": "symlink_not_allowed"}

    digest = _extract_sha256(entry)
    if digest is None:
        missing_evidence.append(f"sha256_missing:{relative_path}")
        return {"path": relative_path, "status": "INVALID", "reason": "sha256_missing"}

    if not _looks_like_sha256(digest):
        conflicting_evidence.append(f"sha256_invalid_format:{relative_path}")
        return {
            "path": relative_path,
            "status": "INVALID",
            "expected_sha256": digest,
            "reason": "sha256_invalid_format",
        }

    file_path = package_root / relative_path
    if not file_path.exists():
        missing_evidence.append(f"file_missing:{relative_path}")
        return {
            "path": relative_path,
            "status": "MISSING",
            "expected_sha256": digest,
            "actual_sha256": None,
        }

    try:
        resolved_file_path = file_path.resolve(strict=True)
    except OSError:
        conflicting_evidence.append(f"manifest_file_unresolvable:{relative_path}")
        return {
            "path": relative_path,
            "status": "INVALID",
            "expected_sha256": digest.lower(),
            "actual_sha256": None,
            "reason": "file_unresolvable",
        }

    if not _is_within_directory(resolved_file_path, package_root_resolved):
        conflicting_evidence.append(f"manifest_file_not_under_package:{relative_path}")
        return {
            "path": relative_path,
            "status": "INVALID",
            "expected_sha256": digest.lower(),
            "actual_sha256": None,
            "reason": "not_under_package",
        }

    if not file_path.is_file():
        conflicting_evidence.append(f"manifest_path_not_file:{relative_path}")
        return {
            "path": relative_path,
            "status": "INVALID",
            "expected_sha256": digest,
            "actual_sha256": None,
            "reason": "path_not_file",
        }

    try:
        actual = read_digest(file_path)
    except OSError:
        conflicting_evidence.append(f"manifest_file_unreadable:{relative_path}")
        return {
            "path": relative_path,
            "status": "INVALID",
            "expected_sha256": digest.lower(),
            "actual_sha256": None,
            "reason": "file_unreadable",
        }
    if actual != digest.lower():
        conflicting_evidence.append(f"sha256_mismatch:{relative_path}")
        return {
            "path": relative_path,
            "status": "MISMATCH",
            "expected_sha256": digest.lower(),
            "actual_sha256": actual,
        }

    return {
        "path": relative_path,
        "status": "MATCH",
        "expected_sha256": digest.lower(),
        "actual_sha256": actual,
    }


def _read_package_proof(
    *,
    opener,
    package_root: Path,
    package_root_resolved: Path,
    entry: dict[str, Any],
    missing_evidence: list[str],
    conflicting_evidence: list[str],
    warnings: list[str],
    proof_kind: str,
    verification_flag: str,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    content = b""

    def read_proof_digest(path: Path) -> str:
        nonlocal content
        with opener(path) as handle:
            content = bounded(handle)
        return hashlib.sha256(content).hexdigest()

    file_result = _verify_manifest_file_entry(
        package_root=package_root,
        package_root_resolved=package_root_resolved,
        entry=entry,
        missing_evidence=missing_evidence,
        conflicting_evidence=conflicting_evidence,
        warnings=warnings,
        read_digest=read_proof_digest,
    )
    relative_path = file_result["path"]
    result = {
        "status": file_result["status"],
        "checked": True,
        "path": relative_path,
        "file": file_result,
        verification_flag: False,
    }
    if file_result["status"] != "MATCH":
        return result, None

    try:
        proof = json.loads(
            content.decode("utf-8"),
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_nonstandard_json_constant,
        )
        if isinstance(proof, dict):
            return result, proof
        error = "json_not_object"
    except DuplicateJsonObjectKeyError:
        error = "json_duplicate_key"
    except (json.JSONDecodeError, NonStandardJsonConstantError, RecursionError):
        error = "json_invalid"
    except UnicodeDecodeError:
        error = "json_unreadable"

    reason = f"{proof_kind}_proof_{error}"
    conflicting_evidence.append(f"{reason}:{relative_path}")
    result.update({"status": "INVALID", "reason": reason})
    return result, None


def _verify_issuer_proof_entry(
    *,
    opener,
    package_root: Path,
    package_root_resolved: Path,
    entry: Any,
    missing_evidence: list[str],
    conflicting_evidence: list[str],
    warnings: list[str],
) -> dict[str, Any]:
    if entry is None:
        return _issuer_proof_not_provided()

    if not isinstance(entry, dict):
        conflicting_evidence.append("issuer_proof_entry_not_object")
        return {
            "status": "INVALID",
            "checked": True,
            "path": None,
            "identity_verified": False,
            "reason": "entry_not_object",
        }

    result, proof = _read_package_proof(
        opener=opener,        package_root=package_root,
        package_root_resolved=package_root_resolved,
        entry=entry,
        missing_evidence=missing_evidence,
        conflicting_evidence=conflicting_evidence,
        warnings=warnings,
        proof_kind="issuer",
        verification_flag="identity_verified",
    )
    if proof is None:
        return result

    relative_path = result["path"]
    unknown_fields = set(proof) - ISSUER_PROOF_FIELDS
    if unknown_fields:
        conflicting_evidence.append(f"issuer_proof_json_unknown_fields:{relative_path}")
        result.update({"status": "INVALID", "reason": "issuer_proof_json_unknown_fields"})
        return result

    missing_fields = [
        field
        for field in ISSUER_PROOF_REQUIRED_FIELDS
        if not isinstance(proof.get(field), str) or not proof.get(field, "").strip()
    ]
    if missing_fields:
        for field in missing_fields:
            missing_evidence.append(f"issuer_proof_field_missing:{relative_path}:{field}")
        result.update({"status": "INVALID", "reason": "issuer_proof_required_field_missing"})
        return result

    result.update(
        {
            "status": "PRESENT",
            "issuer": proof["issuer"],
            "statement": proof["statement"],
            "identity_verified": False,
        }
    )
    return result


def _verify_timestamp_proof_entry(
    *,
    opener,
    package_root: Path,
    package_root_resolved: Path,
    entry: Any,
    local_subject_sha256s: set[str],
    missing_evidence: list[str],
    conflicting_evidence: list[str],
    warnings: list[str],
) -> dict[str, Any]:
    if entry is None:
        return _timestamp_proof_not_provided()

    if not isinstance(entry, dict):
        conflicting_evidence.append("timestamp_proof_entry_not_object")
        return {"status": "INVALID", "checked": True, "path": None, "reason": "entry_not_object"}

    result, proof = _read_package_proof(
        opener=opener,        package_root=package_root,
        package_root_resolved=package_root_resolved,
        entry=entry,
        missing_evidence=missing_evidence,
        conflicting_evidence=conflicting_evidence,
        warnings=warnings,
        proof_kind="timestamp",
        verification_flag="external_verified",
    )
    if proof is None:
        return result

    relative_path = result["path"]
    unknown_fields = set(proof) - TIMESTAMP_PROOF_FIELDS
    if unknown_fields:
        conflicting_evidence.append(f"timestamp_proof_json_unknown_fields:{relative_path}")
        result.update({"status": "INVALID", "reason": "timestamp_proof_json_unknown_fields"})
        return result

    missing_fields = [
        field
        for field in TIMESTAMP_PROOF_REQUIRED_FIELDS
        if not isinstance(proof.get(field), str) or not proof.get(field, "").strip()
    ]
    if missing_fields:
        for field in missing_fields:
            missing_evidence.append(f"timestamp_proof_field_missing:{relative_path}:{field}")
        result.update({"status": "INVALID", "reason": "timestamp_proof_required_field_missing"})
        return result

    if not _is_valid_claimed_at(proof["claimed_at"]):
        conflicting_evidence.append(f"timestamp_proof_claimed_at_invalid:{relative_path}")
        result.update({"status": "INVALID", "reason": "timestamp_proof_claimed_at_invalid"})
        return result

    if not _is_canonical_sha256(proof["subject_sha256"]):
        conflicting_evidence.append(f"timestamp_proof_subject_sha256_invalid:{relative_path}")
        result.update({"status": "INVALID", "reason": "timestamp_proof_subject_sha256_invalid"})
        return result

    subject_sha256 = proof["subject_sha256"]
    if subject_sha256 not in local_subject_sha256s:
        conflicting_evidence.append(f"timestamp_proof_subject_sha256_mismatch:{relative_path}")
        result.update(
            {
                "status": "INVALID",
                "reason": "timestamp_proof_subject_sha256_mismatch",
                "subject_sha256": subject_sha256,
            }
        )
        return result

    result.update(
        {
            "status": "PRESENT",
            "claimed_at": proof["claimed_at"],
            "subject_sha256": subject_sha256,
        }
    )
    return result


def _verify_witness_proof_entry(
    *,
    opener,
    package_root: Path,
    package_root_resolved: Path,
    entry: Any,
    local_subject_sha256s: set[str],
    missing_evidence: list[str],
    conflicting_evidence: list[str],
    warnings: list[str],
) -> dict[str, Any]:
    if entry is None:
        return _witness_proof_not_provided()

    if not isinstance(entry, dict):
        conflicting_evidence.append("witness_proof_entry_not_object")
        return {"status": "INVALID", "checked": True, "path": None, "reason": "entry_not_object"}

    result, proof = _read_package_proof(
        opener=opener,        package_root=package_root,
        package_root_resolved=package_root_resolved,
        entry=entry,
        missing_evidence=missing_evidence,
        conflicting_evidence=conflicting_evidence,
        warnings=warnings,
        proof_kind="witness",
        verification_flag="signature_verified",
    )
    if proof is None:
        return result

    relative_path = result["path"]
    unknown_fields = set(proof) - WITNESS_PROOF_FIELDS
    if unknown_fields:
        conflicting_evidence.append(f"witness_proof_json_unknown_fields:{relative_path}")
        result.update({"status": "INVALID", "reason": "witness_proof_json_unknown_fields"})
        return result

    missing_fields = [
        field
        for field in WITNESS_PROOF_REQUIRED_FIELDS
        if not isinstance(proof.get(field), str) or not proof.get(field, "").strip()
    ]
    if missing_fields:
        for field in missing_fields:
            missing_evidence.append(f"witness_proof_field_missing:{relative_path}:{field}")
        result.update({"status": "INVALID", "reason": "witness_proof_required_field_missing"})
        return result

    subject_sha256 = proof["subject_sha256"]
    if not _is_canonical_sha256(subject_sha256):
        conflicting_evidence.append(f"witness_proof_subject_sha256_invalid:{relative_path}")
        result.update({"status": "INVALID", "reason": "witness_proof_subject_sha256_invalid"})
        return result

    if subject_sha256 not in local_subject_sha256s:
        conflicting_evidence.append(f"witness_proof_subject_mismatch:{relative_path}")
        result.update(
            {
                "status": "SUBJECT_MISMATCH",
                "reason": "witness_proof_subject_mismatch",
                "subject_sha256": subject_sha256,
            }
        )
        return result

    result.update(
        {
            "status": "PRESENT",
            "witness_id": proof["witness_id"],
            "statement": proof["statement"],
            "subject_sha256": subject_sha256,
        }
    )
    return result


def _issuer_proof_not_provided() -> dict[str, Any]:
    return {"status": "NOT_PROVIDED", "checked": False, "path": None, "identity_verified": False}


def _timestamp_proof_not_provided() -> dict[str, Any]:
    return {"status": "NOT_PROVIDED", "checked": False, "path": None, "external_verified": False}


def _witness_proof_not_provided() -> dict[str, Any]:
    return {"status": "NOT_PROVIDED", "checked": False, "path": None, "signature_verified": False}


def _collect_local_subject_sha256s(files: list[dict[str, Any]]) -> set[str]:
    subjects: set[str] = set()
    # Only verified local file hashes are local subject evidence. Top-level manifest
    # hashes are claims and must not bind timestamp or witness subjects unless they
    # are also backed by a matched local file entry.
    for file_result in files:
        if file_result.get("status") != "MATCH":
            continue
        value = file_result.get("actual_sha256")
        if isinstance(value, str) and _looks_like_sha256(value.lower()):
            subjects.add(value.lower())
    return subjects


def _extract_sha256(entry: dict[str, Any]) -> str | None:
    algorithm = entry.get("algorithm")
    if algorithm is not None and algorithm != "sha256":
        return None
    value = entry.get("sha256")
    return value if isinstance(value, str) else None


def _is_within_directory(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
    except ValueError:
        return False
    return True


def _looks_like_sha256(value: str) -> bool:
    if len(value) != 64:
        return False
    try:
        int(value, 16)
    except ValueError:
        return False
    return True


def _is_canonical_sha256(value: str) -> bool:
    return len(value) == 64 and all(character in "0123456789abcdef" for character in value)


def _is_valid_claimed_at(value: str) -> bool:
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.tzinfo.utcoffset(parsed) is not None


def _sha256_file(file_path: Path, opener) -> str:
    digest = hashlib.sha256()
    with opener(file_path) as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _build_response(
    *,
    status: str,
    package_root: Path,
    manifest_path: Path,
    files: list[dict[str, Any]],
    issuer_proof: dict[str, Any],
    timestamp_proof: dict[str, Any],
    witness_proof: dict[str, Any],
    missing_evidence: list[str],
    conflicting_evidence: list[str],
    warnings: list[str],
    manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "verifier_version": VERIFICATION_PACKAGE_HASH_CORE_VERSION,
        "profile": VERIFICATION_PACKAGE_MANIFEST_SCHEMA_VERSION,
        "reasons": sorted(set(missing_evidence + conflicting_evidence + warnings)),
        "result_contract_version": VERIFICATION_PACKAGE_RESULT_VERSION,
        "result_dimensions": {
            "integrity": status,
            "authentication": "NOT_PERFORMED",
            "identity_trust": "NOT_ESTABLISHED",
            "time": "NOT_AUTHENTICATED",
            "policy": "NOT_EVALUATED",
        },
        "human_final_authority": True,
        "status": status,
        "verified": False,
        "advisory_only": True,
        "public_safe": True,
        "truth_guarantee": False,
        "human_review_required": True,
        "package_path": str(package_root),
        "manifest_path": str(manifest_path),
        "package_id": manifest.get("package_id") if manifest else None,
        "record_id": manifest.get("record_id") if manifest else None,
        "schema_version": manifest.get("schema_version") if manifest else None,
        "checks": {
            "manifest_present": manifest is not None,
            "manifest_files_checked": len(files),
            "sha256_only": True,
            "sha256": "PASS" if status == "INTEGRITY_ONLY" else "NOT_CHECKED",
            "blake3": "NOT_APPLICABLE",
            "signature": "NOT_APPLICABLE",
            "key_match": "NOT_APPLICABLE",
            "size": "NOT_APPLICABLE",
            "inventory": "PASS" if status == "INTEGRITY_ONLY" else "NOT_CHECKED",
            "schema": "PASS" if status == "INTEGRITY_ONLY" else "NOT_CHECKED",
            "issuer_proof_checked": issuer_proof.get("checked", False),
            "issuer_proof_present": issuer_proof.get("status") == "PRESENT",
            "issuer_identity_verified": issuer_proof.get("identity_verified", False),
            "timestamp_proof_checked": timestamp_proof.get("checked", False),
            "timestamp_proof_present": timestamp_proof.get("status") == "PRESENT",
            "external_timestamp_verified": timestamp_proof.get("external_verified", False),
            "witness_proof_checked": witness_proof.get("checked", False),
            "witness_proof_present": witness_proof.get("status") == "PRESENT",
            "signatures_verified": False,
            "witnesses_verified": False,
        },
        "files": files,
        "issuer_proof": issuer_proof,
        "timestamp_proof": timestamp_proof,
        "witness_proof": witness_proof,
        "missing_evidence": sorted(set(missing_evidence)),
        "conflicting_evidence": sorted(set(conflicting_evidence)),
        "warnings": sorted(set(warnings)),
    }


__all__ = [
    "VERIFICATION_PACKAGE_HASH_CORE_VERSION",
    "VERIFICATION_PACKAGE_RESULT_VERSION",
    "VERIFICATION_PACKAGE_MANIFEST_SCHEMA_VERSION",
    "VerificationPackageStatus",
    "verify_verification_package",
]
