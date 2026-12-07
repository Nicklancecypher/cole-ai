
import hashlib
import hmac

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import settings
from app.main import app
from app.whatsapp import service as whatsapp_service


TEST_APP_SECRET = "test-meta-app-secret"


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(
        settings,
        "whatsapp_verify_token",
        SecretStr("test-webhook-token"),
    )
    monkeypatch.setattr(
        settings,
        "whatsapp_app_secret",
        SecretStr(TEST_APP_SECRET),
    )
    monkeypatch.setattr(
        settings,
        "database_path",
        tmp_path / "whatsapp_test.db",
    )

    with TestClient(app) as test_client:
        yield test_client


def create_signature(payload: bytes) -> str:
    digest = hmac.new(
        TEST_APP_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()

    return f"sha256={digest}"


def test_valid_webhook_verification_returns_challenge(client):
    response = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "test-webhook-token",
            "hub.challenge": "test-challenge-123",
        },
    )

    assert response.status_code == 200
    assert response.text == "test-challenge-123"
    assert response.headers["content-type"].startswith("text/plain")


def test_invalid_verification_token_is_rejected(client):
    response = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong-token",
            "hub.challenge": "test-challenge-123",
        },
    )

    assert response.status_code == 403


def test_invalid_verification_mode_is_rejected(client):
    response = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "invalid",
            "hub.verify_token": "test-webhook-token",
            "hub.challenge": "test-challenge-123",
        },
    )

    assert response.status_code == 403


def test_missing_challenge_is_rejected(client):
    response = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "test-webhook-token",
        },
    )

    assert response.status_code == 403


def test_missing_webhook_configuration_fails_closed(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "whatsapp_verify_token",
        None,
    )

    response = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "test-webhook-token",
            "hub.challenge": "test-challenge-123",
        },
    )

    assert response.status_code == 503


def test_valid_webhook_signature_is_accepted(client):
    payload = b'{"object":"whatsapp_business_account","entry":[]}'

    response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers={
            "X-Hub-Signature-256": create_signature(payload),
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "status": "accepted",
        "message_count": 0,
        "created_count": 0,
        "duplicate_count": 0,
    }


def test_invalid_webhook_signature_is_rejected(client):
    payload = b'{"object":"whatsapp_business_account","entry":[]}'

    response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers={
            "X-Hub-Signature-256": "sha256=" + ("0" * 64),
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 401


def test_missing_webhook_signature_is_rejected(client):
    response = client.post(
        "/webhooks/whatsapp",
        content=b'{"object":"whatsapp_business_account"}',
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 401


def test_malformed_webhook_signature_is_rejected(client):
    response = client.post(
        "/webhooks/whatsapp",
        content=b'{"object":"whatsapp_business_account"}',
        headers={
            "X-Hub-Signature-256": "sha256=not-a-valid-digest",
        },
    )

    assert response.status_code == 401


def test_missing_app_secret_fails_closed(client, monkeypatch):
    monkeypatch.setattr(
        settings,
        "whatsapp_app_secret",
        None,
    )

    payload = b'{"object":"whatsapp_business_account"}'

    response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers={
            "X-Hub-Signature-256": create_signature(payload),
        },
    )

    assert response.status_code == 503



def test_valid_text_message_is_normalized(client):
    payload = (
        b'{"object":"whatsapp_business_account","entry":['
        b'{"changes":[{"value":{'
        b'"metadata":{"phone_number_id":"123456789"},'
        b'"messages":[{'
        b'"id":"wamid.test123",'
        b'"from":"254712345678",'
        b'"timestamp":"1796450000",'
        b'"type":"text",'
        b'"text":{"body":"Hello COLE AI"}'
        b'}]}}]}]}'
    )

    response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers={"X-Hub-Signature-256": create_signature(payload)},
    )

    assert response.status_code == 200
    assert response.json() == {
        "status": "accepted",
        "message_count": 1,
        "created_count": 1,
        "duplicate_count": 0,
    }


def test_status_only_notification_is_accepted(client):
    payload = (
        b'{"object":"whatsapp_business_account","entry":['
        b'{"changes":[{"value":{"statuses":[{"id":"wamid.status123"}]}}]}]}'
    )

    response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers={"X-Hub-Signature-256": create_signature(payload)},
    )

    assert response.status_code == 200
    assert response.json()["message_count"] == 0


def test_non_text_message_is_normalized_without_text_content(client):
    payload = (
        b'{"object":"whatsapp_business_account","entry":['
        b'{"changes":[{"value":{"messages":[{'
        b'"id":"wamid.image123",'
        b'"from":"254712345678",'
        b'"timestamp":"1796450000",'
        b'"type":"image",'
        b'"image":{"id":"media123"}'
        b'}]}}]}]}'
    )

    response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers={"X-Hub-Signature-256": create_signature(payload)},
    )

    assert response.status_code == 200
    assert response.json()["message_count"] == 1


def test_invalid_json_payload_is_rejected(client):
    payload = b'{"object":'

    response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers={"X-Hub-Signature-256": create_signature(payload)},
    )

    assert response.status_code == 400


def test_malformed_message_is_rejected(client):
    payload = (
        b'{"object":"whatsapp_business_account","entry":['
        b'{"changes":[{"value":{"messages":[{'
        b'"id":"wamid.invalid",'
        b'"timestamp":"1796450000",'
        b'"type":"text",'
        b'"text":{"body":"Missing sender"}'
        b'}]}}]}]}'
    )

    response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers={"X-Hub-Signature-256": create_signature(payload)},
    )

    assert response.status_code == 400


def test_duplicate_webhook_delivery_is_not_persisted_twice(client):
    payload = (
        b'{"object":"whatsapp_business_account","entry":['
        b'{"changes":[{"value":{'
        b'"metadata":{"phone_number_id":"123456789"},'
        b'"messages":[{'
        b'"id":"wamid.duplicate123",'
        b'"from":"254712345678",'
        b'"timestamp":"1796450000",'
        b'"type":"text",'
        b'"text":{"body":"Hello COLE AI"}'
        b'}]}}]}]}'
    )

    headers = {
        "X-Hub-Signature-256": create_signature(payload),
    }

    first_response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers=headers,
    )

    second_response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers=headers,
    )

    assert first_response.status_code == 200
    assert first_response.json()["created_count"] == 1
    assert first_response.json()["duplicate_count"] == 0

    assert second_response.status_code == 200
    assert second_response.json()["created_count"] == 0
    assert second_response.json()["duplicate_count"] == 1


def test_invalid_signature_never_processes_messages(
    client,
    monkeypatch,
):
    def unexpected_processing(message):
        raise AssertionError(
            "Message processing must not run for invalid signatures."
        )

    monkeypatch.setattr(
        whatsapp_service,
        "process_incoming_message",
        unexpected_processing,
    )

    payload = (
        b'{"object":"whatsapp_business_account","entry":['
        b'{"changes":[{"value":{"messages":[{'
        b'"id":"wamid.unauthorized123",'
        b'"from":"254712345678",'
        b'"timestamp":"1796450000",'
        b'"type":"text",'
        b'"text":{"body":"Unauthorized"}'
        b'}]}}]}]}'
    )

    response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers={
            "X-Hub-Signature-256": "sha256=" + ("0" * 64),
        },
    )

    assert response.status_code == 401


def test_oversized_webhook_body_is_rejected(client):
    from app.whatsapp.router import MAX_WEBHOOK_BODY_BYTES

    payload = b"x" * (MAX_WEBHOOK_BODY_BYTES + 1)

    response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers={
            "X-Hub-Signature-256": create_signature(payload),
        },
    )

    assert response.status_code == 413


def test_unexpected_webhook_object_is_rejected(client):
    payload = b'{"object":"unexpected_object","entry":[]}'

    response = client.post(
        "/webhooks/whatsapp",
        content=payload,
        headers={
            "X-Hub-Signature-256": create_signature(payload),
        },
    )

    assert response.status_code == 400


def test_database_failure_is_not_acknowledged_as_success(
    client,
    monkeypatch,
):
    import sqlite3

    def fail_processing(_message):
        raise sqlite3.OperationalError("Simulated database failure")

    monkeypatch.setattr(
        whatsapp_service,
        "process_incoming_message",
        fail_processing,
    )

    payload = (
        b'{"object":"whatsapp_business_account","entry":['
        b'{"changes":[{"value":{"messages":[{'
        b'"id":"wamid.databasefailure123",'
        b'"from":"254712345678",'
        b'"timestamp":"1796450000",'
        b'"type":"text",'
        b'"text":{"body":"Database failure test"}'
        b'}]}}]}]}'
    )

    with TestClient(app, raise_server_exceptions=False) as failing_client:
        response = failing_client.post(
            "/webhooks/whatsapp",
            content=payload,
            headers={
                "X-Hub-Signature-256": create_signature(payload),
            },
        )

    assert response.status_code == 500
