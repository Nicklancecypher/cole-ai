import pytest

from app.approvals import repository, service
from app.approvals.schemas import ApprovalCreate


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "app.approvals.repository.settings.database_path",
        tmp_path / "service_test.db",
    )
    connection = repository.get_connection()
    connection.close()


def sample_request(**overrides):
    data = {
        "action_type": "whatsapp_reply",
        "source": "whatsapp",
        "sensitivity": "sensitive",
        "payload": {
            "recipient": "254712345678",
            "message": "Hello",
        },
        "expires_in_seconds": 3600,
    }
    data.update(overrides)
    return ApprovalCreate(**data)


def test_service_creates_pending_approval(database):
    result = service.create_approval(sample_request())

    assert result.status == "pending"
    assert result.action_type == "whatsapp_reply"
    assert result.source == "whatsapp"
    assert result.payload["message"] == "Hello"
    assert len(result.payload_hash) == 64
    assert result.execution_authorized is False


def test_service_retrieves_existing_approval(database):
    created = service.create_approval(sample_request())

    retrieved = service.get_approval(created.request_id)

    assert retrieved.request_id == created.request_id
    assert retrieved.status == "pending"
    assert retrieved.payload_hash == created.payload_hash


def test_service_raises_for_missing_approval(database):
    with pytest.raises(repository.ApprovalNotFoundError):
        service.get_approval("missing-approval")


def test_service_lists_approvals_and_total(database):
    first = service.create_approval(sample_request())
    second = service.create_approval(
        sample_request(action_type="contact_update")
    )

    approvals, total = service.list_approvals()

    assert total == 2
    assert {item.request_id for item in approvals} == {
        first.request_id,
        second.request_id,
    }


def test_service_filters_approvals_by_status(database):
    created = service.create_approval(sample_request())

    service.decide_approval(
        request_id=created.request_id,
        decision="approved",
        expected_payload_hash=created.payload_hash,
        reason="Reviewed",
    )

    approvals, total = service.list_approvals(status="approved")

    assert total == 1
    assert approvals[0].request_id == created.request_id
    assert approvals[0].status == "approved"


def test_service_approves_request_without_authorizing_execution(database):
    created = service.create_approval(sample_request())

    result = service.decide_approval(
        request_id=created.request_id,
        decision="approved",
        expected_payload_hash=created.payload_hash,
        reason="Owner approved",
    )

    assert result.status == "approved"
    assert result.decision_actor == "owner"
    assert result.execution_authorized is False


def test_service_rejects_request(database):
    created = service.create_approval(sample_request())

    result = service.decide_approval(
        request_id=created.request_id,
        decision="rejected",
        expected_payload_hash=created.payload_hash,
        reason="Not approved",
    )

    assert result.status == "rejected"
    assert result.execution_authorized is False


def test_service_rejects_incorrect_payload_hash(database):
    created = service.create_approval(sample_request())

    with pytest.raises(repository.ApprovalIntegrityError):
        service.decide_approval(
            request_id=created.request_id,
            decision="approved",
            expected_payload_hash="a" * 64,
            reason=None,
        )

    assert service.get_approval(created.request_id).status == "pending"


def test_service_prevents_duplicate_decisions(database):
    created = service.create_approval(sample_request())

    service.decide_approval(
        request_id=created.request_id,
        decision="approved",
        expected_payload_hash=created.payload_hash,
        reason=None,
    )

    with pytest.raises(repository.ApprovalStateConflictError):
        service.decide_approval(
            request_id=created.request_id,
            decision="rejected",
            expected_payload_hash=created.payload_hash,
            reason=None,
        )


def test_service_cancels_pending_request(database):
    created = service.create_approval(sample_request())

    result = service.cancel_approval(
        request_id=created.request_id,
        reason="Owner cancelled",
    )

    assert result.status == "cancelled"
    assert result.execution_authorized is False


def test_service_cannot_cancel_terminal_request(database):
    created = service.create_approval(sample_request())

    service.decide_approval(
        request_id=created.request_id,
        decision="approved",
        expected_payload_hash=created.payload_hash,
        reason=None,
    )

    with pytest.raises(repository.ApprovalStateConflictError):
        service.cancel_approval(
            request_id=created.request_id,
            reason="Too late",
        )


def test_service_returns_audit_history(database):
    created = service.create_approval(sample_request())

    service.decide_approval(
        request_id=created.request_id,
        decision="approved",
        expected_payload_hash=created.payload_hash,
        reason="Reviewed",
    )

    events = service.get_approval_audit(created.request_id)

    assert len(events) == 2
    assert events[0]["event_type"] == "created"
    assert events[1]["event_type"] == "approved"
    assert events[1]["actor"] == "owner"


def test_service_audit_lookup_rejects_missing_request(database):
    with pytest.raises(repository.ApprovalNotFoundError):
        service.get_approval_audit("missing-approval")
