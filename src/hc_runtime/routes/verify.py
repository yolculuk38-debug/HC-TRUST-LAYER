"""Verification, continuity, and federation routes for HC:// reference runtime."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from hc_runtime.contracts import advisory_response
from hc_runtime.contracts import QR_VERIFICATION_RESPONSE_KEYS
from hc_runtime.contracts.decision_engine import TrustState
from hc_runtime.qr_spoof_protection import QRRiskLevel, inspect_qr_spoof_protection
from hc_runtime.contracts.redaction import redact_secret_like_text
from hc_runtime.state import ABUSE_SIGNAL_TRACKER, DECISION_ENGINE, EVENT_STORE, FEDERATION_RELAY, PIPELINE, POLICY_ENGINE, QUEUE_STORE
from hc_trust.canonicalization import CanonicalizationError, strict_json_loads

router = APIRouter()


class VerifyRequest(BaseModel):
    qr_input: str


def _incident_matches(group_keys: list[str]) -> int:
    if not group_keys:
        return 0
    keys = set(group_keys)
    return sum(
        1
        for item in QUEUE_STORE.escalation_queue
        if item.get("source") == "qr-spoof-risk"
        and item.get("risk_level") in {QRRiskLevel.HIGH.value, QRRiskLevel.INCIDENT.value}
        and keys.intersection(set(item.get("risk_group_keys", [])))
    )


def _canonical_qr_payload(payload: dict[str, object]) -> dict[str, object]:
    """Return QR verification payloads in the public contract key order."""

    return {key: payload[key] for key in QR_VERIFICATION_RESPONSE_KEYS}


def _qr_input_valid(*, record_id: str, qr_input: str) -> bool:
    """Return whether input identifies the requested HC:// record."""

    stripped = qr_input.strip()
    if stripped.lower().startswith("hc://"):
        return stripped[5:] == record_id
    try:
        structured_input = strict_json_loads(stripped)
    except CanonicalizationError:
        return False
    return (
        isinstance(structured_input, dict)
        and isinstance(structured_input.get("record_id"), str)
        and bool(structured_input["record_id"].strip())
        and structured_input["record_id"] == record_id
    )


def _public_check_status(*, checked: bool, passed: bool, withheld: bool) -> str:
    if withheld:
        return "withheld"
    if not checked:
        return "not_checked"
    return "pass" if passed else "fail"


def _run_qr_flow(*, record_id: str, qr_input: str) -> dict[str, object]:
    QUEUE_STORE.enqueue_verification({"record_id": record_id, "qr_input": qr_input})

    pipeline_result = PIPELINE.run(record_id=record_id, qr_input=qr_input)
    spoof_protection = inspect_qr_spoof_protection(record_id=record_id, qr_input=qr_input)
    replay_warning = spoof_protection.replay_warning
    continuity_ok = "continuity-warning" not in qr_input.lower() and "continuity-warning" not in record_id.lower()
    degraded_mode = "degraded" in qr_input.lower() or "degraded" in record_id.lower() or not continuity_ok

    risk_level = spoof_protection.risk_level
    repeated_high_matches = _incident_matches(spoof_protection.risk_group_keys)
    if risk_level is QRRiskLevel.HIGH and repeated_high_matches:
        risk_level = QRRiskLevel.INCIDENT

    high_or_incident = risk_level in {QRRiskLevel.HIGH, QRRiskLevel.INCIDENT}
    qr_input_valid = _qr_input_valid(record_id=record_id, qr_input=qr_input)
    bridge = pipeline_result["canonical_bridge"]
    canonical_lookup_status = bridge["lookup_status"]
    withheld_reason = None
    if not qr_input_valid:
        withheld_reason = "qr_input_not_bound"
    elif high_or_incident:
        withheld_reason = "qr_risk"
    elif bridge["found"] and not bridge["malformed"] and not bridge["record_id_match"]:
        withheld_reason = "record_id_mismatch"
    canonical_checks = {
        "schema": _public_check_status(
            checked=pipeline_result["schema_result"]["checked"],
            passed=pipeline_result["schema_result"]["valid"],
            withheld=withheld_reason is not None,
        ),
        "content_hash": _public_check_status(
            checked=pipeline_result["hash_result"]["checked"],
            passed=pipeline_result["hash_result"]["hash_verified"],
            withheld=withheld_reason is not None,
        ),
        "withheld_reason": withheld_reason,
    }
    schema_valid = canonical_checks["schema"] == "pass"
    hash_verified = canonical_checks["content_hash"] == "pass"
    replay_for_decision = replay_warning

    trust_state, warnings = DECISION_ENGINE.classify(
        record_id=record_id,
        qr_input=qr_input,
        schema_valid=schema_valid,
        hash_verified=hash_verified,
        continuity_ok=continuity_ok,
        replay_warning=replay_for_decision,
    )
    if high_or_incident:
        trust_state = TrustState.REVIEW_REQUIRED

    policy = POLICY_ENGINE.evaluate(
        trust_state=trust_state,
        replay_warning=replay_for_decision,
        degraded_mode=degraded_mode,
    )
    human_review_recommended = high_or_incident
    escalation_queued = False
    incident_summary = {
        "active": risk_level is QRRiskLevel.INCIDENT,
        "group_keys": spoof_protection.risk_group_keys,
        "related_high_findings": repeated_high_matches + 1 if risk_level is QRRiskLevel.INCIDENT else 0,
    }

    pipeline_warnings = list(pipeline_result["trust_assignment"]["warnings"])
    if not qr_input_valid:
        pipeline_warnings.append(
            "QR input could not be safely bound to the requested record identity; canonical schema and digest "
            "results are not promoted to public verification."
        )
    elif high_or_incident:
        pipeline_warnings.append(
            "High-risk or incident-level QR spoof indicators prevent canonical schema and digest results from being "
            "promoted to public verification."
        )
    warnings = [
        *warnings,
        *pipeline_warnings,
        *spoof_protection.warnings,
        *policy["warnings"],
    ]
    abuse_signals = ABUSE_SIGNAL_TRACKER.inspect(
        record_id=record_id,
        schema_valid=qr_input_valid,
        qr_risk_level=risk_level,
        qr_risk_reasons=spoof_protection.risk_reasons,
        qr_risk_group_keys=spoof_protection.risk_group_keys,
        replay_warning=replay_warning,
        degraded_mode=degraded_mode,
    )
    warnings.extend(abuse_signals.warnings)
    if human_review_recommended and not any("high-risk or incident-level qr spoof" in warning.lower() for warning in warnings):
        warnings.append("Human-supervised validation is recommended for high-risk or incident-level QR spoof indicators.")

    EVENT_STORE.append_trust_transition(record_id=record_id, trust_state=trust_state.value, warnings=warnings)
    EVENT_STORE.append_continuity_checkpoint(record_id=record_id, continuity_ok=continuity_ok, warnings=warnings)

    if replay_warning:
        escalation_queued = True
        QUEUE_STORE.enqueue_replay_warning({"record_id": record_id, "source": "qr-verification"})
        QUEUE_STORE.enqueue_escalation({"record_id": record_id, "reason": "replay_warning", "source": "qr-verification"})
        EVENT_STORE.append_replay_warning(record_id=record_id, reason="Replay marker detected in advisory QR input.")

    if high_or_incident:
        escalation_queued = True
        QUEUE_STORE.enqueue_escalation(
            {
                "record_id": record_id,
                "reason": "qr_spoof_risk",
                "source": "qr-spoof-risk",
                "risk_level": risk_level.value,
                "risk_reasons": spoof_protection.risk_reasons,
                "risk_group_keys": spoof_protection.risk_group_keys,
                "incident_summary": incident_summary,
                "advisory_only": True,
                "public_safe": True,
                "truth_guarantee": False,
            }
        )
    if policy["advisory_downgrade"] and not escalation_queued:
        escalation_queued = True
        QUEUE_STORE.enqueue_escalation({"record_id": record_id, "reason": "advisory_downgrade"})

    if degraded_mode:
        EVENT_STORE.append_runtime_event(
            event_type="runtime_recovery_mode",
            record_id=record_id,
            details={"degraded_detected": True, "recovery_mode": True, "failover_safe": True},
        )

    payload = advisory_response(
        record_id=record_id,
        message=(
            "Advisory HC:// runtime flow executed: request → validator pipeline → trust-state engine "
            "→ event append → response contract → continuity history."
        ),
        warnings=warnings,
        escalation_required=escalation_queued,
    )
    payload["trust_state"] = trust_state.value
    payload["replay_warning"] = replay_warning
    payload["continuity_warning"] = not continuity_ok
    payload["degraded_runtime"] = degraded_mode
    payload["recovery_mode"] = degraded_mode
    payload["public_exposure"] = policy["public_exposure"]
    payload["qr_risk_level"] = risk_level.value
    payload["qr_risk_reasons"] = spoof_protection.risk_reasons
    payload["human_review_recommended"] = human_review_recommended
    payload["escalation_queued"] = escalation_queued
    abuse_signal_summary = abuse_signals.summary()
    payload["incident_summary"] = incident_summary
    payload["canonical_lookup_status"] = canonical_lookup_status
    payload["schema_valid"] = schema_valid
    payload["hash_verified"] = hash_verified
    payload["canonical_checks"] = canonical_checks
    payload["qr_scan_summary"] = {
        "warning_count": len(warnings),
        "risk_reason_count": len(spoof_protection.risk_reasons),
        "escalation_queued": escalation_queued,
        "human_review_recommended": human_review_recommended,
        "risk_level": risk_level.value,
        "abuse_signal_level": abuse_signal_summary["signal_level"],
        "abuse_signal_reasons": abuse_signal_summary["reasons"],
        "abuse_pattern_counts": abuse_signal_summary["pattern_counts"],
        "abuse_warnings": abuse_signal_summary["warnings"],
        "advisory_only": abuse_signal_summary["advisory_only"],
        "public_safe": abuse_signal_summary["public_safe"],
        "truth_guarantee": abuse_signal_summary["truth_guarantee"],
        "request_denied": abuse_signal_summary["request_denied"],
        "human_final_authority": abuse_signal_summary["human_final_authority"],
    }
    return _canonical_qr_payload(payload)


@router.get("/verify/{record_id}")
def verify(record_id: str) -> dict[str, object]:
    EVENT_STORE.append_continuity_checkpoint(record_id=record_id, continuity_ok=True, warnings=[])
    return advisory_response(
        record_id=record_id,
        message=(
            "HC:// reference runtime placeholder response. "
            "Advisory only with no truth guarantee, no canonical record mutation, "
            "and no private data exposure."
        ),
        warnings=["Reference runtime response is advisory and requires human-supervised validation."],
    )


@router.post("/verify/{record_id}")
def verify_qr(record_id: str, request: VerifyRequest) -> dict[str, object]:
    return _run_qr_flow(record_id=record_id, qr_input=request.qr_input)


@router.get("/qr/{record_id}")
def verify_qr_get(record_id: str) -> dict[str, object]:
    return _run_qr_flow(record_id=record_id, qr_input=f"hc://{record_id}")


@router.get("/verify/{record_id}/history")
def verify_history(record_id: str) -> dict[str, object]:
    events = EVENT_STORE.history(record_id)
    return {
        "record_id": redact_secret_like_text(record_id),
        "advisory_only": True,
        "runtime_stage": "prototype",
        "verification_mode": "advisory",
        "public_safe": True,
        "traceable": True,
        "truth_guarantee": False,
        "warnings": [],
        "human_review_required": False,
        "replay_warning_visible": any(event["event_type"] == "replay_warning" for event in events),
        "trust_state_transitions": [e for e in events if e["event_type"] == "trust_state_transition"],
        "events": events,
    }


@router.post("/federation/review")
def federation_review(payload: dict[str, object]) -> dict[str, object]:
    record_id = str(payload.get("record_id", "unknown-record"))
    replay_warning = bool(payload.get("replay_warning", False))
    degraded_mode = bool(payload.get("degraded_mode", False))

    relay = FEDERATION_RELAY.review(record_id=record_id, degraded_mode=degraded_mode, replay_warning=replay_warning)
    EVENT_STORE.append_runtime_event(
        event_type="federation_review_placeholder",
        record_id=record_id,
        details={"local_only": True, "networking": False, "relay": relay},
    )

    warnings = [
        "Federation routing remains advisory in the HC:// reference runtime with no objective-truth guarantee."
    ]
    return {
        "status": "ADVISORY",
        "advisory_only": True,
        "runtime_stage": "prototype",
        "verification_mode": "advisory",
        "public_safe": True,
        "traceable": True,
        "truth_guarantee": False,
        "human_review_required": bool(warnings),
        "message": "Federation review placeholder accepted for human-supervised validation routing.",
        "warnings": warnings,
        "relay": relay,
    }
