import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.approvals import repository
from app.core.config import settings


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setattr(
        settings,
        "database_path",
        tmp_path / "test_approvals.db",
    )
    # Initialize schema before individual operations.
    connection = repository.get_connection()
    connection.close()
    return settings.database_path


def create_request(request_id="approval-test-1", expires_at="2030-01-01T00:00:00+00:00"):
    payload_json = repository.canonicalize_payload(
        {"recipient": "254712345678", "message": "Hello"}
    )
    payload_hash = repository.calculate_payload_hash(payload_json)

    record = repository.create_approval_request(
        request_id=request_id,
        action_type="whatsapp_reply",
        payload_json=payload_json,
        payload_hash=payload_hash,
        source="whatsapp",
        sensitivity="sensitive",
        created_at="2029-01-01T00:00:00+00:00",
        expires_at=expires_at,
    )
    return record, payload_hash


def audit_events(request_id):
    return repository.get_approval_audit_events(request_id)


def test_create_request_persists_pending_record_and_audit(database):
    record, payload_hash = create_request()

    assert record["status"] == "pending"
    assert record["payload_hash"] == payload_hash
    assert repository.get_approval_request(record["request_id"]) is not None

    events = audit_events(record["request_id"])
    assert len(events) == 1
    assert events[0]["event_type"] == "created"
    assert events[0]["actor"] == "system"


def test_duplicate_request_id_is_rejected(database):
    create_request()

    with pytest.raises(sqlite3.IntegrityError):
        create_request()


def test_payload_canonicalization_is_order_independent():
    first = repository.canonicalize_payload({"b": 2, "a": 1})
    second = repository.canonicalize_payload({"a": 1, "b": 2})

    assert first == second
    assert repository.calculate_payload_hash(first) == (
        repository.calculate_payload_hash(second)
    )


def test_successful_approval_records_owner_decision(database):
    record, digest = create_request()

    result = repository.decide_approval_request(
        request_id=record["request_id"],
        decision="approved",
        expected_payload_hash=digest,
        reason="Owner reviewed",
        now="2029-01-02T00:00:00+00:00",
    )

    assert result["status"] == "approved"
    assert result["decision_actor"] == "owner"
    assert result["decision_reason"] == "Owner reviewed"

    events = audit_events(record["request_id"])
    assert len(events) == 2
    assert events[-1]["event_type"] == "approved"
    assert events[-1]["actor"] == "owner"


def test_rejection_records_owner_decision(database):
    record, digest = create_request()

    result = repository.decide_approval_request(
        request_id=record["request_id"],
        decision="rejected",
        expected_payload_hash=digest,
        reason="Not appropriate",
        now="2029-01-02T00:00:00+00:00",
    )

    assert result["status"] == "rejected"
    assert audit_events(record["request_id"])[-1]["event_type"] == "rejected"


def test_unknown_request_cannot_be_decided(database):
    with pytest.raises(repository.ApprovalNotFoundError):
        repository.decide_approval_request(
            request_id="missing",
            decision="approved",
            expected_payload_hash="a" * 64,
            reason=None,
            now="2029-01-02T00:00:00+00:00",
        )


def test_wrong_expected_hash_is_rejected_without_state_change(database):
    record, _ = create_request()

    with pytest.raises(repository.ApprovalIntegrityError):
        repository.decide_approval_request(
            request_id=record["request_id"],
            decision="approved",
            expected_payload_hash="a" * 64,
            reason=None,
            now="2029-01-02T00:00:00+00:00",
        )

    stored = repository.get_approval_request(record["request_id"])
    assert stored["status"] == "pending"
    assert len(audit_events(record["request_id"])) == 1


def test_database_payload_tampering_is_detected(database):
    record, digest = create_request()

    connection = repository.get_connection()
    try:
        connection.execute(
            "UPDATE approval_requests SET payload_json = ? WHERE request_id = ?",
            ('{"message":"Tampered"}', record["request_id"]),
        )
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(repository.ApprovalIntegrityError):
        repository.decide_approval_request(
            request_id=record["request_id"],
            decision="approved",
            expected_payload_hash=digest,
            reason=None,
            now="2029-01-02T00:00:00+00:00",
        )

    stored = repository.get_approval_request(record["request_id"])
    assert stored["status"] == "pending"
    assert len(audit_events(record["request_id"])) == 1


def test_expired_request_cannot_be_approved_and_is_audited(database):
    record, digest = create_request(
        expires_at="2029-01-01T00:00:00+00:00"
    )

    with pytest.raises(repository.ApprovalExpiredError):
        repository.decide_approval_request(
            request_id=record["request_id"],
            decision="approved",
            expected_payload_hash=digest,
            reason=None,
            now="2029-01-02T00:00:00+00:00",
        )

    stored = repository.get_approval_request(record["request_id"])
    assert stored["status"] == "expired"
    assert [event["event_type"] for event in audit_events(record["request_id"])] == [
        "created", "expired"
    ]


def test_expire_pending_requests_expires_only_overdue_requests(database):
    overdue, _ = create_request(
        "overdue",
        "2029-01-01T00:00:00+00:00",
    )
    current, _ = create_request(
        "not-overdue",
        "2031-01-01T00:00:00+00:00",
    )

    count = repository.expire_pending_requests("2030-01-01T00:00:00+00:00")

    assert count == 1
    assert repository.get_approval_request(overdue["request_id"])["status"] == "expired"
    assert repository.get_approval_request(current["request_id"])["status"] == "pending"


def test_repeated_expiration_does_not_duplicate_audit_events(database):
    record, _ = create_request(
        expires_at="2029-01-01T00:00:00+00:00"
    )

    first = repository.expire_pending_requests("2030-01-01T00:00:00+00:00")
    second = repository.expire_pending_requests("2030-01-01T00:00:00+00:00")

    assert first == 1
    assert second == 0
    assert [event["event_type"] for event in audit_events(record["request_id"])] == [
        "created", "expired"
    ]


def test_cancel_pending_request(database):
    record, _ = create_request()

    result = repository.cancel_approval_request(
        request_id=record["request_id"],
        reason="Owner cancelled",
        now="2029-01-02T00:00:00+00:00",
    )

    assert result["status"] == "cancelled"
    assert audit_events(record["request_id"])[-1]["event_type"] == "cancelled"


def test_terminal_request_cannot_be_decided_again(database):
    record, digest = create_request()

    repository.decide_approval_request(
        request_id=record["request_id"],
        decision="approved",
        expected_payload_hash=digest,
        reason=None,
        now="2029-01-02T00:00:00+00:00",
    )

    with pytest.raises(repository.ApprovalStateConflictError):
        repository.decide_approval_request(
            request_id=record["request_id"],
            decision="rejected",
            expected_payload_hash=digest,
            reason=None,
            now="2029-01-03T00:00:00+00:00",
        )

    assert len(audit_events(record["request_id"])) == 2


def test_audit_events_cannot_be_updated_or_deleted(database):
    record, _ = create_request()

    connection = repository.get_connection()
    try:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "UPDATE approval_audit_events SET actor = 'attacker'"
            )
        connection.rollback()

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("DELETE FROM approval_audit_events")
        connection.rollback()
    finally:
        connection.close()

    assert len(audit_events(record["request_id"])) == 1


def test_concurrent_decisions_have_exactly_one_winner(database):
    record, digest = create_request()

    def decide(choice):
        try:
            result = repository.decide_approval_request(
                request_id=record["request_id"],
                decision=choice,
                expected_payload_hash=digest,
                reason=None,
                now="2029-01-02T00:00:00+00:00",
            )
            return result["status"]
        except repository.ApprovalStateConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(decide, ["approved", "rejected"] * 4))

    assert sum(value in {"approved", "rejected"} for value in results) == 1
    assert results.count("conflict") == 7

    events = audit_events(record["request_id"])
    assert len(events) == 2
    assert events[1]["event_type"] in {"approved", "rejected"}
