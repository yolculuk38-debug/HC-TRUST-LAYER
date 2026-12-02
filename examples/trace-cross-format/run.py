"""Offline comparison of package integrity and one TRACE v0.2 fixture signature."""

from __future__ import annotations

import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from hc_trust.canonicalization import canonicalize_json, strict_json_loads
from hc_trust.verification_package import verify_verification_package

TRACE_REVISION = "516fae0709642ea09a0b1f299f8a75f7fb5dc358"
RECORD_PATH = "conformance/tests/vectors/signed_root.json"
RECORD_SHA256 = "5b070a09c278d2730438d38ea2b542f437ae7c8b23e6b36b345aa0bed8572aab"
CONTEXT_PATH = "examples/delegation-link/03-valid-root-only.json"
CONTEXT_SHA256 = "28621d6507cfe35eaa9feb9983ae11c073f3dddeb4ed7ed12a02be6297a57aa5"
PROFILE = "tag:agentrust-io.com,2026:trace-v0.2"


def pinned_bytes(checkout: Path, name: str, expected: str) -> bytes:
    value = (checkout / name).read_bytes()
    if sha256(value).hexdigest() != expected:
        raise ValueError(f"Unexpected fixture bytes: {name}; expected TRACE {TRACE_REVISION}")
    return value


def base64url(value: str, size: int) -> bytes:
    raw = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
    if len(raw) != size or base64.urlsafe_b64encode(raw).decode().rstrip("=") != value:
        raise ValueError("Unexpected encoding or length")
    return raw


def fixture_signature(record_bytes: bytes, fixture_key: dict | None) -> str:
    """Check only the signed bytes under the externally configured fixture key."""
    record = strict_json_loads(record_bytes.decode("utf-8"))
    if not isinstance(record, dict) or record.get("eat_profile") != PROFILE:
        return "UNSUPPORTED_RECORD"
    signature = record.pop("signature", None)
    if signature is None:
        return "NOT_PRESENT"
    if fixture_key is None:
        return "NOT_CHECKED_NO_FIXTURE_KEY"
    if (
        fixture_key.get("kty") != "OKP"
        or fixture_key.get("crv") != "Ed25519"
        or record.get("cnf") != {"jwk": fixture_key}
    ):
        return "KEY_MISMATCH"
    if not isinstance(signature, str):
        return "REJECTED"
    key = Ed25519PublicKey.from_public_bytes(base64url(fixture_key["x"], 32))
    try:
        key.verify(base64url(signature, 64), canonicalize_json(record))
    except (InvalidSignature, ValueError):
        return "REJECTED"
    return "MATCHES_FIXTURE_KEY"


def package_result(record_bytes: bytes, digest: str) -> dict:
    with TemporaryDirectory(prefix="hc-trace-benchmark-") as directory:
        folder = Path(directory)
        (folder / "trace.json").write_bytes(record_bytes)
        manifest = {
            "schema_version": "HC-LOCAL-VERIFICATION-MANIFEST-V1",
            "package_id": "HC-TRACE-CROSS-FORMAT-EXAMPLE",
            "record_id": "TRACE-SIGNED-ROOT-FIXTURE",
            "files": [{"path": "trace.json", "sha256": digest, "role": "opaque"}],
        }
        (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        result = verify_verification_package(folder)
    return {
        **result["result_dimensions"],
        "truth_guarantee": result["truth_guarantee"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace_checkout", type=Path)
    args = parser.parse_args()
    original = pinned_bytes(args.trace_checkout, RECORD_PATH, RECORD_SHA256)
    context = pinned_bytes(args.trace_checkout, CONTEXT_PATH, CONTEXT_SHA256)
    fixture_key, = strict_json_loads(context.decode("utf-8"))["context"]["trusted_root_keys"]
    record = strict_json_loads(original.decode("utf-8"))
    changed = canonicalize_json({**record, "subject": "spiffe://example.invalid/changed"})
    unsigned = canonicalize_json({key: value for key, value in record.items() if key != "signature"})
    cases = (
        ("original", original, RECORD_SHA256, fixture_key, "VERIFIED", "MATCHES_FIXTURE_KEY"),
        ("changed", changed, RECORD_SHA256, fixture_key, "INVALID", "REJECTED"),
        ("changed_and_rehashed", changed, sha256(changed).hexdigest(), fixture_key, "VERIFIED", "REJECTED"),
        ("signature_missing", unsigned, sha256(unsigned).hexdigest(), fixture_key, "VERIFIED", "NOT_PRESENT"),
        ("fixture_key_missing", original, RECORD_SHA256, None, "VERIFIED", "NOT_CHECKED_NO_FIXTURE_KEY"),
    )
    outcomes = []
    for name, payload, digest, trusted_key, integrity, signature in cases:
        hc = package_result(payload, digest)
        observed = fixture_signature(payload, trusted_key)
        matches = hc == {
            "integrity": integrity,
            "authentication": "NOT_PERFORMED",
            "identity_trust": "NOT_ESTABLISHED",
            "time": "NOT_AUTHENTICATED",
            "policy": "NOT_EVALUATED",
            "truth_guarantee": False,
        } and observed == signature
        outcomes.append({"case": name, "hc": hc, "fixture_signature": observed, "passed": matches})
    print(json.dumps({"trace_revision": TRACE_REVISION, "cases": outcomes}, indent=2))
    return 0 if all(outcome["passed"] for outcome in outcomes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
