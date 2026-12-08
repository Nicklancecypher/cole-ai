import pytest
from pydantic import ValidationError

from app.approvals.schemas import (
    ApprovalCreate,
    ApprovalDecision,
    ApprovalSensitivity,
    ApprovalStatus,
)


def valid_payload(**overrides):
    data = {
        "action_type": "whatsapp_reply",
        "source": "whatsapp",
        "sensitivity": "sensitive",
        "payload": {"recipient": "254712345678", "message": "Hello"},
    }
    data.update(overrides)
    return data


def test_approval_create_accepts_valid_request():
    request = ApprovalCreate(**valid_payload())

    assert request.action_type == "whatsapp_reply"
    assert request.sensitivity == ApprovalSensitivity.SENSITIVE
    assert request.expires_in_seconds == 3600


def test_approval_create_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        ApprovalCreate(**valid_payload(owner_verified=True))


@pytest.mark.parametrize(
    "action_type",
    ["WhatsApp", "1action", "bad action", "", "a" * 101],
)
def test_approval_create_rejects_invalid_action_type(action_type):
    with pytest.raises(ValidationError):
        ApprovalCreate(**valid_payload(action_type=action_type))


@pytest.mark.parametrize(
    "source",
    ["WhatsApp", "1source", "bad source", "", "a" * 51],
)
def test_approval_create_rejects_invalid_source(source):
    with pytest.raises(ValidationError):
        ApprovalCreate(**valid_payload(source=source))


@pytest.mark.parametrize("sensitivity", ["unknown", "urgent", ""])
def test_approval_create_rejects_invalid_sensitivity(sensitivity):
    with pytest.raises(ValidationError):
        ApprovalCreate(**valid_payload(sensitivity=sensitivity))


@pytest.mark.parametrize("expiry", [59, 604801, 0, -1])
def test_approval_create_rejects_invalid_expiry(expiry):
    with pytest.raises(ValidationError):
        ApprovalCreate(**valid_payload(expires_in_seconds=expiry))


@pytest.mark.parametrize(
    "payload",
    [
        {"value": float("nan")},
        {"value": float("inf")},
        {"value": object()},
    ],
)
def test_approval_create_rejects_non_json_payload_values(payload):
    with pytest.raises(ValidationError):
        ApprovalCreate(**valid_payload(payload=payload))


def test_approval_decision_accepts_valid_hash():
    decision = ApprovalDecision(
        decision="approved",
        expected_payload_hash="a" * 64,
        reason="Reviewed",
    )

    assert decision.decision == "approved"


@pytest.mark.parametrize("decision", ["pending", "cancelled", "expired", "execute"])
def test_approval_decision_rejects_invalid_decision(decision):
    with pytest.raises(ValidationError):
        ApprovalDecision(
            decision=decision,
            expected_payload_hash="a" * 64,
        )


@pytest.mark.parametrize("digest", ["invalid", "A" * 64, "a" * 63, "a" * 65])
def test_approval_decision_rejects_invalid_hash(digest):
    with pytest.raises(ValidationError):
        ApprovalDecision(
            decision="approved",
            expected_payload_hash=digest,
        )


def test_approval_decision_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        ApprovalDecision(
            decision="approved",
            expected_payload_hash="a" * 64,
            execution_authorized=True,
        )


def test_approval_status_has_only_terminal_and_pending_states():
    assert {item.value for item in ApprovalStatus} == {
        "pending", "approved", "rejected", "cancelled", "expired"
    }
