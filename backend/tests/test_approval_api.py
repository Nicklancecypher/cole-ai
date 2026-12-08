import pytest
from fastapi.testclient import TestClient

from app.approvals import repository
from app.core.config import settings
from app.main import app


OWNER_HEADERS = {
    "X-COLE-OWNER-TOKEN": (
        settings.owner_api_token.get_secret_value()
    )
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(
        settings,
        "database_path",
        tmp_path / "api_test.db",
    )

    with TestClient(app) as test_client:
        yield test_client


def create_payload(**overrides):
    payload = {
        "action_type": "whatsapp_reply",
        "source": "whatsapp",
        "sensitivity": "sensitive",
        "payload": {
            "recipient": "254712345678",
            "message": "Hello",
        },
        "expires_in_seconds": 3600,
    }
    payload.update(overrides)
    return payload


def create_approval(client, **overrides):
    response = client.post(
        "/approvals",
        headers=OWNER_HEADERS,
        json=create_payload(**overrides),
    )
    assert response.status_code == 201
    return response.json()


def test_approval_creation_requires_owner_authentication(client):
    response = client.post(
        "/approvals",
        json=create_payload(),
    )

    assert response.status_code == 401


def test_approval_list_requires_owner_authentication(client):
    response = client.get("/approvals")

    assert response.status_code == 401


def test_approval_detail_requires_owner_authentication(client):
    response = client.get("/approvals/missing")

    assert response.status_code == 401


def test_approval_decision_requires_owner_authentication(client):
    response = client.post(
        "/approvals/missing/decision",
        json={
            "decision": "approved",
            "expected_payload_hash": "a" * 64,
        },
    )

    assert response.status_code == 401


def test_approval_cancellation_requires_owner_authentication(client):
    response = client.post(
        "/approvals/missing/cancel",
        json={},
    )

    assert response.status_code == 401


def test_approval_audit_requires_owner_authentication(client):
    response = client.get("/approvals/missing/audit")

    assert response.status_code == 401


def test_owner_can_create_approval(client):
    data = create_approval(client)

    assert data["status"] == "pending"
    assert data["action_type"] == "whatsapp_reply"
    assert data["execution_authorized"] is False
    assert len(data["payload_hash"]) == 64


def test_creation_rejects_unknown_fields(client):
    response = client.post(
        "/approvals",
        headers=OWNER_HEADERS,
        json=create_payload(owner_verified=True),
    )

    assert response.status_code == 422


def test_owner_can_retrieve_approval(client):
    created = create_approval(client)

    response = client.get(
        f"/approvals/{created['request_id']}",
        headers=OWNER_HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["request_id"] == created["request_id"]
    assert response.json()["execution_authorized"] is False


def test_missing_approval_returns_404(client):
    response = client.get(
        "/approvals/nonexistent",
        headers=OWNER_HEADERS,
    )

    assert response.status_code == 404


def test_owner_can_list_approvals(client):
    create_approval(client)
    create_approval(client, action_type="contact_update")

    response = client.get(
        "/approvals",
        headers=OWNER_HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert len(response.json()["approvals"]) == 2


def test_owner_can_filter_approvals_by_status(client):
    created = create_approval(client)

    client.post(
        f"/approvals/{created['request_id']}/decision",
        headers=OWNER_HEADERS,
        json={
            "decision": "approved",
            "expected_payload_hash": created["payload_hash"],
        },
    )

    response = client.get(
        "/approvals?status=approved",
        headers=OWNER_HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["approvals"][0]["status"] == "approved"


def test_invalid_status_filter_is_rejected(client):
    response = client.get(
        "/approvals?status=unknown",
        headers=OWNER_HEADERS,
    )

    assert response.status_code == 422


def test_owner_can_approve_exact_payload(client):
    created = create_approval(client)

    response = client.post(
        f"/approvals/{created['request_id']}/decision",
        headers=OWNER_HEADERS,
        json={
            "decision": "approved",
            "expected_payload_hash": created["payload_hash"],
            "reason": "Reviewed and approved",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["decision_actor"] == "owner"
    assert response.json()["execution_authorized"] is False


def test_owner_can_reject_approval(client):
    created = create_approval(client)

    response = client.post(
        f"/approvals/{created['request_id']}/decision",
        headers=OWNER_HEADERS,
        json={
            "decision": "rejected",
            "expected_payload_hash": created["payload_hash"],
            "reason": "Not appropriate",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert response.json()["execution_authorized"] is False


def test_wrong_payload_hash_returns_409(client):
    created = create_approval(client)

    response = client.post(
        f"/approvals/{created['request_id']}/decision",
        headers=OWNER_HEADERS,
        json={
            "decision": "approved",
            "expected_payload_hash": "a" * 64,
        },
    )

    assert response.status_code == 409

    detail = client.get(
        f"/approvals/{created['request_id']}",
        headers=OWNER_HEADERS,
    )
    assert detail.json()["status"] == "pending"


def test_duplicate_decision_returns_409(client):
    created = create_approval(client)
    path = f"/approvals/{created['request_id']}/decision"
    body = {
        "decision": "approved",
        "expected_payload_hash": created["payload_hash"],
    }

    first = client.post(path, headers=OWNER_HEADERS, json=body)
    second = client.post(path, headers=OWNER_HEADERS, json=body)

    assert first.status_code == 200
    assert second.status_code == 409


def test_owner_can_cancel_pending_approval(client):
    created = create_approval(client)

    response = client.post(
        f"/approvals/{created['request_id']}/cancel",
        headers=OWNER_HEADERS,
        json={"reason": "Owner cancelled"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["execution_authorized"] is False


def test_cannot_cancel_approved_request(client):
    created = create_approval(client)

    client.post(
        f"/approvals/{created['request_id']}/decision",
        headers=OWNER_HEADERS,
        json={
            "decision": "approved",
            "expected_payload_hash": created["payload_hash"],
        },
    )

    response = client.post(
        f"/approvals/{created['request_id']}/cancel",
        headers=OWNER_HEADERS,
        json={},
    )

    assert response.status_code == 409


def test_owner_can_retrieve_audit_history(client):
    created = create_approval(client)

    client.post(
        f"/approvals/{created['request_id']}/decision",
        headers=OWNER_HEADERS,
        json={
            "decision": "approved",
            "expected_payload_hash": created["payload_hash"],
        },
    )

    response = client.get(
        f"/approvals/{created['request_id']}/audit",
        headers=OWNER_HEADERS,
    )

    assert response.status_code == 200
    events = response.json()
    assert len(events) == 2
    assert events[0]["event_type"] == "created"
    assert events[1]["event_type"] == "approved"


def test_audit_for_missing_approval_returns_404(client):
    response = client.get(
        "/approvals/missing/audit",
        headers=OWNER_HEADERS,
    )

    assert response.status_code == 404


def test_expired_approval_cannot_be_approved(client):
    # Insert an already-expired request directly to test the HTTP boundary.
    payload_json = repository.canonicalize_payload({"message": "Expired"})
    digest = repository.calculate_payload_hash(payload_json)

    repository.create_approval_request(
        request_id="expired-api-test",
        action_type="whatsapp_reply",
        payload_json=payload_json,
        payload_hash=digest,
        source="whatsapp",
        sensitivity="sensitive",
        created_at="2020-01-01T00:00:00+00:00",
        expires_at="2020-01-02T00:00:00+00:00",
    )

    response = client.post(
        "/approvals/expired-api-test/decision",
        headers=OWNER_HEADERS,
        json={
            "decision": "approved",
            "expected_payload_hash": digest,
        },
    )

    assert response.status_code == 410

    detail = client.get(
        "/approvals/expired-api-test",
        headers=OWNER_HEADERS,
    )
    assert detail.json()["status"] == "expired"


def test_approval_response_never_authorizes_execution(client):
    created = create_approval(client)

    decision = client.post(
        f"/approvals/{created['request_id']}/decision",
        headers=OWNER_HEADERS,
        json={
            "decision": "approved",
            "expected_payload_hash": created["payload_hash"],
        },
    )

    assert decision.status_code == 200
    assert decision.json()["execution_authorized"] is False
