import pytest

from signed_export_package import (
    build_export_checksum_package,
    build_signed_export_package,
    verify_export_checksum_package,
    verify_signed_export_package,
)


def test_export_package_reports_checksum_not_signature():
    package = build_export_checksum_package(
        payload={"record_id": "HC-EXAMPLE-1"},
        signer_id_claim="unverified-publisher",
    )

    result = verify_export_checksum_package(package)

    assert "signature" not in package
    assert result["integrity_status"] == "CHECKSUM_MATCH"
    assert result["checksum_valid"] is True
    assert result["signature_verified"] is False
    assert result["signer_identity_verified"] is False
    assert result["advisory_only"] is True
    assert result["truth_guarantee"] is False


def test_export_package_detects_payload_changes():
    package = build_export_checksum_package(
        payload={"record_id": "HC-EXAMPLE-1"},
        signer_id_claim="unverified-publisher",
    )
    package["payload"]["record_id"] = "HC-EXAMPLE-2"

    result = verify_export_checksum_package(package)

    assert result["integrity_status"] == "CHECKSUM_MISMATCH"
    assert result["checksum_valid"] is False
    assert "checksum_mismatch" in result["reasons"]
    assert result["signature_verified"] is False


def test_legacy_signature_declarations_are_not_accepted():
    package = {
        "signed_export_package_version": "HC-SIGNED-EXPORT-V1",
        "signer_id": "any-name",
        "signature": "caller-supplied-value",
        "payload": {"record_id": "HC-EXAMPLE-1"},
    }

    result = verify_export_checksum_package(package)

    assert result["integrity_status"] == "NOT_CHECKED"
    assert result["checksum_valid"] is False
    assert result["signature_verified"] is False
    assert result["signer_identity_verified"] is False


def test_legacy_function_names_warn_and_do_not_create_signatures():
    with pytest.warns(DeprecationWarning, match="does not create a signature"):
        package = build_signed_export_package(
            payload={"record_id": "HC-EXAMPLE-1"},
            signer_id="unverified-publisher",
        )

    with pytest.warns(DeprecationWarning, match="does not verify a signature"):
        result = verify_signed_export_package(package)

    assert "signature" not in package
    assert result["checksum_valid"] is True
    assert result["signature_verified"] is False
