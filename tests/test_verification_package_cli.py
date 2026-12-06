import hashlib
import json

from hc_trust.cli import main
from hc_trust.verification_package import VERIFICATION_PACKAGE_MANIFEST_SCHEMA_VERSION


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _write_manifest(package, files, package_id="HC-PKG-CLI", record_id="HC-RECORD-CLI"):
    (package / "manifest.json").write_text(
        json.dumps(
            {
                "schema_version": VERIFICATION_PACKAGE_MANIFEST_SCHEMA_VERSION,
                "package_id": package_id,
                "record_id": record_id,
                "files": files,
            },
            sort_keys=True,
        ),
        encoding="utf-8",
    )


def test_verify_package_cli_returns_three_for_unsigned_package(tmp_path, capsys):
    package = tmp_path / "package"
    artifact = package / "metadata" / "source-info.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_text("source-ok", encoding="utf-8")
    _write_manifest(
        package,
        [
            {
                "path": "metadata/source-info.json",
                "sha256": _sha256_text("source-ok"),
            }
        ],
    )

    exit_code = main(["verify-package", str(package)])
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 3
    assert output["status"] == "INTEGRITY_ONLY"
    assert output["verified"] is False
    assert output["advisory_only"] is True
    assert output["public_safe"] is True
    assert output["truth_guarantee"] is False


def test_verify_package_cli_summary_returns_three_for_unsigned_package(tmp_path, capsys):
    package = tmp_path / "package"
    artifact = package / "metadata" / "source-info.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_text("source-ok", encoding="utf-8")
    _write_manifest(
        package,
        [
            {
                "path": "metadata/source-info.json",
                "sha256": _sha256_text("source-ok"),
            }
        ],
    )

    exit_code = main(["verify-package", str(package), "--summary"])
    output = capsys.readouterr().out

    assert exit_code == 3
    assert "HC verification package summary" in output
    assert "status: INTEGRITY_ONLY" in output
    assert "verified: false" in output
    assert "package_id: HC-PKG-CLI" in output
    assert "record_id: HC-RECORD-CLI" in output
    assert "files_checked: 1" in output
    assert "issuer_proof: NOT_PROVIDED" in output
    assert "advisory_only: true" in output
    assert "public_safe: true" in output
    assert "truth_guarantee: false" in output


def test_verify_package_cli_returns_one_for_invalid_package(tmp_path, capsys):
    package = tmp_path / "package"
    artifact = package / "metadata" / "source-info.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_text("changed", encoding="utf-8")
    _write_manifest(
        package,
        [
            {
                "path": "metadata/source-info.json",
                "sha256": _sha256_text("original"),
            }
        ],
    )

    exit_code = main(["verify-package", str(package)])
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 1
    assert output["status"] == "INVALID"
    assert output["verified"] is False
    assert "sha256_mismatch:metadata/source-info.json" in output["conflicting_evidence"]


def test_verify_package_cli_summary_returns_one_for_invalid_package(tmp_path, capsys):
    package = tmp_path / "package"
    artifact = package / "metadata" / "source-info.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_text("changed", encoding="utf-8")
    _write_manifest(
        package,
        [
            {
                "path": "metadata/source-info.json",
                "sha256": _sha256_text("original"),
            }
        ],
    )

    exit_code = main(["verify-package", str(package), "--summary"])
    output = capsys.readouterr().out

    assert exit_code == 1
    assert "HC verification package summary" in output
    assert "status: INVALID" in output
    assert "verified: false" in output
    assert "human_review_required: true" in output
    assert "advisory_only: true" in output
    assert "public_safe: true" in output
    assert "truth_guarantee: false" in output
    assert "conflicting_evidence: sha256_mismatch:metadata/source-info.json" in output


def test_verify_package_cli_summary_escapes_manifest_control_characters(tmp_path, capsys):
    package = tmp_path / "package"
    artifact = package / "metadata" / "source-info.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_text("changed", encoding="utf-8")
    _write_manifest(
        package,
        [
            {
                "path": "metadata/source-info.json",
                "sha256": _sha256_text("original"),
            }
        ],
        package_id="HC-PKG\nstatus: VERIFIED",
        record_id="HC-RECORD\r\nverified: true",
    )

    exit_code = main(["verify-package", str(package), "--summary"])
    output = capsys.readouterr().out

    assert exit_code == 1
    assert "status: INVALID" in output
    assert "package_id: HC-PKG\\nstatus: VERIFIED" in output
    assert "record_id: HC-RECORD\\r\\nverified: true" in output
    assert "\nstatus: VERIFIED" not in output
    assert "\nverified: true" not in output
