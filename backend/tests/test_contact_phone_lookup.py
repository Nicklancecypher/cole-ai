import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.contacts import service



OWNER_HEADERS = {
    "X-COLE-OWNER-TOKEN": (
        settings.owner_api_token.get_secret_value()
    )
}


def test_retrieve_contact_by_whatsapp_sender_number(tmp_path, monkeypatch):
    monkeypatch.setattr(
        settings,
        "database_path",
        tmp_path / "test_contacts.db",
    )

    with TestClient(app) as client:
        created = client.post(
            "/contacts",
            headers=OWNER_HEADERS,
            json={
                "display_name": "Test Contact",
                "phone_number": "+254712345678",
            },
        )

        assert created.status_code == 201

        contact = service.retrieve_contact_by_phone_number(
            "254712345678"
        )

        assert contact is not None
        assert contact.contact_id == created.json()["contact_id"]


def test_retrieve_contact_by_phone_number_returns_none_for_unknown_number(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "database_path",
        tmp_path / "test_contacts.db",
    )

    contact = service.retrieve_contact_by_phone_number(
        "254799999999"
    )

    assert contact is None
