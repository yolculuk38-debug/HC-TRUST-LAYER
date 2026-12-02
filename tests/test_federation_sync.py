from federation_sync import FederationStatus, validate_federation_packet


def valid_packet():
    return {
        "federation_version": "HC-FEDERATION-V1",
        "node_id": "node-1",
        "snapshot_hash": "abc123",
        "source_url": "https://example.org/hc/snapshot.json",
        "export_verified": True,
        "snapshot_verified": True,
        "signed": True,
        "consensus": False,
    }


def test_federation_declarations_do_not_grant_trust():
    result = validate_federation_packet(valid_packet())
    assert result["status"] == FederationStatus.UNTRUSTED
    assert result["trusted"] is False
    assert result["trust_signals"] == 3
    assert result["trust_signals_verified"] is False


def test_federation_counts_only_explicit_boolean_declarations():
    packet = valid_packet()
    packet["snapshot_verified"] = "false"
    packet["signed"] = 1

    result = validate_federation_packet(packet)
    assert result["status"] == FederationStatus.UNTRUSTED
    assert result["trust_signals"] == 1


def test_invalid_packet_missing_fields():
    result = validate_federation_packet({})
    assert result["status"] == FederationStatus.INVALID


def test_unsafe_protocol_rejected():
    packet = valid_packet()
    packet["source_url"] = "http://unsafe.local"

    result = validate_federation_packet(packet)
    assert result["status"] == FederationStatus.UNSAFE
