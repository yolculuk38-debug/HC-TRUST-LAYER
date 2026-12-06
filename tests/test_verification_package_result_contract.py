import hashlib
import json
from pathlib import Path
import shutil

import pytest

from hc_trust.cli import main
from hc_trust.verification_package import (
    VerificationPackageStatus,
    _build_response,
    verify_verification_package,
)


@pytest.mark.parametrize(
    "scenario,integrity",
    [
        ("issuer-and-time", "INTEGRITY_ONLY"),
        ("witness-and-opaque-signature", "INTEGRITY_ONLY"),
        ("no-proofs", "INTEGRITY_ONLY"),
        ("changed-payload", "INVALID"),
        ("malformed-proof-with-matching-hash", "INVALID"),
        ("missing-package", "UNVERIFIED"),
    ],
)
def test_local_result_agrees_across_sdk_json_and_summary(tmp_path, capsys, scenario, integrity):
    package = tmp_path / "package"
    if scenario != "missing-package":
        fixture = "signature-witness-fixture" if scenario == "witness-and-opaque-signature" else "valid"
        shutil.copytree(Path("examples/verification-package") / fixture, package)
        manifest_path = package / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if scenario == "no-proofs":
            for key in ("issuer_proof", "timestamp_proof"):
                (package / manifest.pop(key)["path"]).unlink()
        elif scenario == "changed-payload":
            (package / manifest["files"][0]["path"]).write_bytes(b"changed")
        elif scenario == "malformed-proof-with-matching-hash":
            proof = manifest["issuer_proof"]
            (package / proof["path"]).write_bytes(b"{}")
            proof["sha256"] = hashlib.sha256(b"{}").hexdigest()
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    sdk = verify_verification_package(package)
    if scenario == "missing-package":
        assert sdk["status"] == integrity
        assert sdk["verified"] is False
        assert main(["verify-package", str(package)]) == 4
        assert json.loads(capsys.readouterr().out) == sdk
        assert main(["verify-package", str(package), "--summary"]) == 4
        assert "status: UNVERIFIED" in capsys.readouterr().out.splitlines()
        return
    assert sdk["result_contract_version"] == "HC-LOCAL-VERIFICATION-RESULT-V2"
    assert sdk["result_dimensions"] == {
        "integrity": integrity,
        "authentication": "NOT_PERFORMED",
        "identity_trust": "NOT_ESTABLISHED",
        "time": "NOT_AUTHENTICATED",
        "policy": "NOT_EVALUATED",
    }
    assert sdk["human_final_authority"] is True
    assert sdk["truth_guarantee"] is False
    assert sdk["status"] == integrity
    assert sdk["verified"] is (integrity == "VERIFIED")
    if scenario == "issuer-and-time":
        assert sdk["issuer_proof"]["status"] == sdk["timestamp_proof"]["status"] == "PRESENT"
    if scenario == "witness-and-opaque-signature":
        assert sdk["witness_proof"]["status"] == "PRESENT"
        assert sdk["checks"]["signatures_verified"] is False
    expected_exit = 3 if integrity == "INTEGRITY_ONLY" else 1
    assert main(["verify-package", str(package)]) == expected_exit
    assert json.loads(capsys.readouterr().out) == sdk
    assert main(["verify-package", str(package), "--summary"]) == expected_exit
    lines = capsys.readouterr().out.splitlines()
    assert "human_final_authority: true" in lines
    assert f"result_contract_version: {sdk['result_contract_version']}" in lines
    for name, value in sdk["result_dimensions"].items():
        assert f"{name}: {value}" in lines


def test_reserved_review_required_result_agrees_across_sdk_json_and_summary(tmp_path, capsys, monkeypatch):
    # V1 inputs cannot produce this reserved result. Exercise its presentation
    # using the real result builder and a synthetic package diagnostic.
    sdk = _build_response(
        status=VerificationPackageStatus.REVIEW_REQUIRED,
        package_root=tmp_path,
        manifest_path=tmp_path / "manifest.json",
        files=[],
        issuer_proof={},
        timestamp_proof={},
        witness_proof={},
        missing_evidence=[],
        conflicting_evidence=[],
        warnings=["synthetic_review_warning"],
    )
    assert sdk["status"] == sdk["result_dimensions"]["integrity"] == "REVIEW_REQUIRED"
    assert sdk["verified"] is False
    assert sdk["human_review_required"] is True
    assert sdk["human_final_authority"] is True
    assert sdk["truth_guarantee"] is False

    monkeypatch.setattr("hc_trust.cli.verify_verification_package", lambda _: sdk)
    assert main(["verify-package", str(tmp_path)]) == 1
    assert json.loads(capsys.readouterr().out) == sdk
    assert main(["verify-package", str(tmp_path), "--summary"]) == 1
    assert {
        "status: REVIEW_REQUIRED",
        "integrity: REVIEW_REQUIRED",
        "verified: false",
        "human_review_required: true",
        "human_final_authority: true",
        "truth_guarantee: false",
        "warnings: synthetic_review_warning",
    }.issubset(capsys.readouterr().out.splitlines())
