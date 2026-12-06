"""HC offline V2 producer and verifier. A trust anchor is always an external input."""

import base64
from datetime import datetime
from functools import cache
import hashlib
import json
import os
from pathlib import Path
import stat
import uuid

from blake3 import blake3
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from jsonschema import Draft202012Validator, SchemaError
from nacl.bindings import crypto_core_ed25519_is_valid_point

from .canonicalization import canonicalize_json, strict_json_loads
from .package_io import (
    CHUNK,
    MAX_FILES,
    MAX_MANIFEST,
    InvalidPackage,
    Unavailable,
    bounded,
    directory,
    expected_dirs,
    inventory,
    publish,
    regular,
    staging,
    validate_paths,
)
from .package_zip import archive_reader, write_archive
from .verification import DEFAULT_RECORD_SCHEMA_PATH

V2 = "HC-LOCAL-VERIFICATION-MANIFEST-V2"
EXIT = {"VERIFIED": 0, "INVALID": 1, "INTEGRITY_ONLY": 3, "UNVERIFIED": 4, "REVIEW_REQUIRED": 1}
CHECKS = ("schema", "inventory", "size", "sha256", "blake3", "key_match", "signature")


def parse_document(data, *, v2=True):
    if len(data) > MAX_MANIFEST:
        raise InvalidPackage("document_too_large")
    # Limit nesting before allocating containers. JSON structural bytes are ASCII.
    depth = separators = 0
    string = escape = False
    for byte in data:
        if string:
            if escape:
                escape = False
            elif byte == 92:
                escape = True
            elif byte == 34:
                string = False
        elif byte == 34:
            string = True
        elif byte in (91, 123):
            depth += 1
            if depth > (4 if v2 else 64):
                raise InvalidPackage("json_nesting_limit")
        elif byte in (93, 125):
            depth -= 1
        elif byte in (44, 58):
            separators += 1
            if separators > 200_000:
                raise Unavailable("json_item_budget")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InvalidPackage("manifest_json_unreadable") from exc
    obj = strict_json_loads(text)
    if not isinstance(obj, dict):
        raise InvalidPackage("manifest_json_not_object")
    if v2:

        def integer(token):
            if token.startswith("-") or len(token) > 16 or int(token) > 2**53 - 1:
                raise InvalidPackage("invalid_size_token")
            return int(token)

        def reject_float(token):
            raise InvalidPackage("invalid_size_token")

        # strict_json_loads already checked duplicate names and Unicode scalars.
        json.loads(text, parse_int=integer, parse_float=reject_float)
    return obj


@cache
def validator():
    try:
        schema = json.loads(
            DEFAULT_RECORD_SCHEMA_PATH.with_name("manifest-v2.schema.json").read_bytes()
        )
        Draft202012Validator.check_schema(schema)
        return Draft202012Validator(schema)
    except (OSError, ValueError, SchemaError) as exc:
        raise Unavailable("v2_schema_unavailable") from exc


def validate_claim_date(claims):
    when = claims.get("created_at")
    if when is not None:
        try:
            datetime.strptime(when, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError as exc:
            raise InvalidPackage("invalid_created_at") from exc


def validate_input_metadata(claims):
    root = validator()
    schema = root.schema["properties"]["metadata"]
    allowed = schema["properties"]
    unknown = min((name for name in claims if name not in allowed), default=None)
    if unknown is not None:
        # Bound and escape user-controlled field names before sending them to a terminal.
        label = unknown[:64] + ("..." if len(unknown) > 64 else "")
        field = "." + label if label.isascii() and label.isidentifier() else "[" + json.dumps(label) + "]"
        raise InvalidPackage(f"metadata{field}: unknown field (allowed: {', '.join(sorted(allowed))})")
    for error in root.evolve(schema=schema).iter_errors(claims):
        path = "metadata"
        for part in error.path:
            path += f"[{part}]" if isinstance(part, int) else f".{part}"
        if error.validator == "type":
            reason = f"expected {error.validator_value}"
        else:
            reason = f"{error.validator} constraint failed"
        raise InvalidPackage(f"{path}: {reason}")
    try:
        validate_claim_date(claims)
    except InvalidPackage as exc:
        raise InvalidPackage("metadata.created_at: expected a valid UTC calendar date") from exc


def validate_manifest(manifest):
    if not validator().is_valid(manifest):
        raise InvalidPackage("manifest_schema_invalid")
    validate_claim_date(manifest["metadata"])
    paths = [f["path"] for f in manifest["files"]]
    validate_paths(paths)
    if paths != sorted(paths, key=str.encode):
        raise InvalidPackage("unordered_files")


def message(manifest):
    body = {key: value for key, value in manifest.items() if key != "signature"}
    return V2.encode("ascii") + b"\0" + canonicalize_json(body)


def kid(key):
    return "sha256:" + hashlib.sha256(key.public_bytes_raw()).hexdigest()


def keygen(private, public, password):
    if not password:
        raise ValueError("empty_passphrase")
    key = Ed25519PrivateKey.generate()
    pub = key.public_key()
    with (
        staging(private) as (secret, priv_parent, priv_name),
        staging(public) as (spki, pub_parent, pub_name),
    ):
        if os.path.samestat(os.fstat(priv_parent), os.fstat(pub_parent)) and priv_name == pub_name:
            raise ValueError("distinct_key_paths_required")
        with os.fdopen(
            os.open(secret, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb"
        ) as handle:
            handle.write(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.BestAvailableEncryption(password),
                )
            )
        spki.write_bytes(
            pub.public_bytes(
                serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
            )
        )
        # Publish only a non-secret orphan if interrupted between the two renames.
        original = spki.stat()
        publish(spki, pub_parent, pub_name)
        try:
            publish(secret, priv_parent, priv_name)
        except OSError:
            if os.path.samestat(
                original, os.stat(pub_name, dir_fd=pub_parent, follow_symlinks=False)
            ):
                os.unlink(pub_name, dir_fd=pub_parent)
            raise
    return kid(pub)


def digests(handle, output=None):
    sha = hashlib.sha256()
    b3 = blake3()
    size = 0
    while chunk := handle.read(CHUNK):
        size += len(chunk)
        sha.update(chunk)
        b3.update(chunk)
        if output is not None:
            output.write(chunk)
    return {"size": size, "sha256": sha.hexdigest(), "blake3": b3.hexdigest()}


def copy_payload(source, destination):
    entries = []
    initial = source.lstat()
    is_directory = stat.S_ISDIR(initial.st_mode)
    with directory(source if is_directory else source.parent) as root:
        if is_directory and not os.path.samestat(initial, os.fstat(root)):
            raise Unavailable("input_changed")
        if is_directory:
            files, dirs = inventory(root)
            names = sorted(files)
            if set(dirs) != expected_dirs(names):
                raise InvalidPackage("empty_directory")
        else:
            names = [source.name]
        validate_paths(names)
        for name in names:
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with regular(name, root=root) as inp, target.open("xb") as out:
                if not is_directory and not os.path.samestat(initial, os.fstat(inp.fileno())):
                    raise Unavailable("input_changed")
                entries.append({"path": name, **digests(inp, out)})
        if not os.path.samestat(initial, source.lstat()):
            raise Unavailable("input_changed")
        if is_directory and inventory(root) != (files, dirs):
            raise Unavailable("inventory_changed")
    return entries


def create_package(
    source, target, *, signing_key=None, unsigned=False, password=None, metadata=None
):
    source, target = Path(source), Path(target)
    if unsigned == (signing_key is not None):
        raise ValueError("select_one_signing_mode")
    origin = source.resolve(strict=True)
    for path in (target, signing_key, metadata):
        if path is not None and Path(path).resolve().is_relative_to(origin):
            raise ValueError("output_keys_and_metadata_must_be_outside_input")
    claims = {}
    if metadata is not None:
        with regular(metadata) as handle:
            claims = parse_document(bounded(handle))
        validate_input_metadata(claims)
    key = None
    if signing_key is not None:
        with regular(signing_key) as handle:
            encoded = bounded(handle, 64 << 10)
        if not encoded.startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----") or not password:
            raise ValueError("encrypted_pkcs8_required")
        key = serialization.load_pem_private_key(encoded, password)
        if not isinstance(key, Ed25519PrivateKey):
            raise ValueError("ed25519_key_required")
    with staging(target) as (staged, parent, name):
        portable = target.suffix == ".hcpkg"
        folder = staged.parent / "tree" if portable else staged
        folder.mkdir(mode=0o700)
        files = copy_payload(source, folder / "payload")
        manifest = {
            "schema_version": V2,
            "package_id": str(uuid.uuid4()),
            "metadata": claims,
            "files": files,
            "signer": None,
            "signature": None,
        }
        if key is not None:
            manifest["signer"] = {"alg": "Ed25519", "kid": kid(key.public_key())}
            signature = key.sign(message(manifest))
            manifest["signature"] = {
                "alg": "Ed25519",
                "value": base64.urlsafe_b64encode(signature).rstrip(b"=").decode(),
            }
        validate_manifest(manifest)
        encoded = canonicalize_json(manifest)
        if len(encoded) > MAX_MANIFEST:
            raise InvalidPackage("document_too_large")
        (folder / "manifest.json").write_bytes(encoded)
        if portable:
            write_archive(
                staged, folder, ["manifest.json", *("payload/" + e["path"] for e in files)]
            )
        publish(staged, parent, name)
    return manifest["package_id"]


def signature_status(manifest, trusted_key, checks):
    sig = manifest["signature"]
    if sig is None:
        checks.update(key_match="NOT_APPLICABLE", signature="NOT_APPLICABLE")
        return "INTEGRITY_ONLY", "unsigned_manifest"
    raw_sig = base64.urlsafe_b64decode(sig["value"] + "==")
    if (
        base64.urlsafe_b64encode(raw_sig).rstrip(b"=").decode() != sig["value"]
        or not crypto_core_ed25519_is_valid_point(raw_sig[:32])
        or int.from_bytes(raw_sig[32:], "little") >= 2**252 + 27742317777372353535851937790883648493
    ):
        checks["signature"] = "FAIL"
        raise InvalidPackage("invalid_signature_encoding")
    if trusted_key is None:
        raise Unavailable("trusted_key_required")
    try:
        with regular(trusted_key) as handle:
            pem = bounded(handle, 64 << 10)
        pub = serialization.load_pem_public_key(pem)
        if (
            not isinstance(pub, Ed25519PublicKey)
            or pem.strip().replace(b"\r\n", b"\n")
            != pub.public_bytes(
                serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
            ).strip()
            or not crypto_core_ed25519_is_valid_point(pub.public_bytes_raw())
        ):
            raise Unavailable("invalid_trust_anchor")
    except (OSError, ValueError, UnsupportedAlgorithm) as exc:
        raise Unavailable("invalid_trust_anchor") from exc
    if kid(pub) != manifest["signer"]["kid"]:
        checks["key_match"] = "FAIL"
        raise Unavailable("trusted_key_mismatch")
    checks["key_match"] = "PASS"
    try:
        pub.verify(raw_sig, message(manifest))
    except InvalidSignature as exc:
        checks["signature"] = "FAIL"
        raise InvalidPackage("signature_mismatch") from exc
    checks["signature"] = "PASS"
    return "VERIFIED", None


def check_v2(raw, names, dirs, opener, trusted_key, checks):
    checks["schema"] = "FAIL"
    manifest = parse_document(raw)
    validate_manifest(manifest)
    checks["schema"] = "PASS"
    expected = {"manifest.json"} | {"payload/" + e["path"] for e in manifest["files"]}
    if set(names) != expected or (dirs is not None and dirs != expected_dirs(expected)):
        checks["inventory"] = "FAIL"
        raise InvalidPackage("inventory_mismatch")
    checks["inventory"] = "PASS"
    for entry in manifest["files"]:
        with opener("payload/" + entry["path"]) as handle:
            actual = digests(handle)
        mismatches = [k for k in actual if actual[k] != entry[k]]
        if mismatches:
            checks.update(dict.fromkeys(mismatches, "FAIL"))
            raise InvalidPackage("file_mismatch")
    for field in ("size", "sha256", "blake3"):
        checks[field] = "PASS"
    return signature_status(manifest, trusted_key, checks)


def verify(path, trusted_key=None):
    from .verification_package import _verify_v1, VERIFICATION_PACKAGE_MANIFEST_SCHEMA_VERSION as V1

    path = Path(path)
    checks = dict.fromkeys(CHECKS, "NOT_CHECKED")
    profile = None
    try:
        if path.is_dir() and not path.is_symlink():
            with directory(path) as root:
                files, dirs = inventory(root)
                if "manifest.json" in dirs:
                    raise InvalidPackage("manifest_json_not_file")
                if "manifest.json" not in files:
                    raise InvalidPackage("manifest_json_missing")
                with regular("manifest.json", root=root) as handle:
                    raw = bounded(handle)
                document = parse_document(raw, v2=False)
                profile = document.get("schema_version")
                if profile == V1:
                    declared = document.get("files")
                    if isinstance(declared, list) and len(declared) > MAX_FILES:
                        raise Unavailable("legacy_inventory_budget")
                    result = _verify_v1(path, document, files, root)
                    if not os.path.samestat(os.fstat(root), path.stat()) or inventory(root) != (
                        files,
                        dirs,
                    ):
                        raise Unavailable("inventory_changed")
                    return result
                if profile != V2:
                    if not isinstance(profile, str) or not profile:
                        raise InvalidPackage("manifest_schema_invalid:root:required")
                    raise Unavailable("unsupported_profile")
                if trusted_key and Path(trusted_key).resolve().is_relative_to(path.resolve()):
                    trusted_key = None
                status, reason = check_v2(
                    raw, files, set(dirs), lambda n: regular(n, root=root), trusted_key, checks
                )
                if not os.path.samestat(os.fstat(root), path.stat()) or inventory(root) != (
                    files,
                    dirs,
                ):
                    raise Unavailable("inventory_changed")
        else:
            if path.is_symlink():
                raise InvalidPackage("package_path_symlink_not_allowed")
            with regular(path) as handle, archive_reader(handle) as archive:
                if "manifest.json" not in archive.NameToInfo:
                    raise InvalidPackage("manifest_json_missing")
                with archive.open("manifest.json") as inp:
                    raw = bounded(inp)
                profile = parse_document(raw, v2=False).get("schema_version")
                if not isinstance(profile, str) or not profile:
                    raise InvalidPackage("manifest_schema_invalid:root:required")
                if profile != V2:
                    raise Unavailable("unsupported_portable_profile")
                names = archive.namelist()
                status, reason = check_v2(raw, names, None, archive.open, trusted_key, checks)
    except (OSError, Unavailable, UnsupportedAlgorithm) as exc:
        status = "UNVERIFIED"
        reason = str(exc) if isinstance(exc, Unavailable) else "input_unavailable"
    except (ValueError, RecursionError, OverflowError) as exc:
        status = "INVALID"
        reason = str(exc) if isinstance(exc, InvalidPackage) else "manifest_json_invalid"
        if getattr(exc, "reason", "") == "duplicate_json_property":
            reason = "manifest_json_duplicate_key"
    return {
        "result_contract_version": "HC-LOCAL-VERIFICATION-RESULT-V2",
        "identity_trust": "NOT_ESTABLISHED",
        "time": "NOT_AUTHENTICATED",
        "status": status,
        "verified": status == "VERIFIED",
        "profile": profile if isinstance(profile, str) else None,
        "checks": checks,
        "reasons": [reason] if reason else [],
        "conflicting_evidence": [reason] if status == "INVALID" else [],
        "truth_guarantee": False,
        "human_review_required": True,
        "human_final_authority": True,
        "advisory_only": True,
    }
