from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.priorities.engine import evaluate_priority
from app.priorities.schemas import (
    PriorityAssessmentRequest,
    PriorityLevel,
    SensitivityLevel,
)


NOW = datetime(
    2026, 12, 3, 12, 0,
    tzinfo=timezone.utc,
)


def make_request(**overrides):
    data = {
        "item_id": "test-item",
        "summary": "Test priority assessment",
        "urgency": 2,
        "importance": 2,
        "consequence": 2,
        "source_reliability": 2,
    }

    data.update(overrides)

    return PriorityAssessmentRequest(**data)


def test_low_priority_item_is_p3():
    result = evaluate_priority(
        make_request(
            urgency=0,
            importance=0,
            consequence=0,
        ),
        now=NOW,
    )

    assert result.priority == PriorityLevel.P3
    assert result.score == 0
    assert result.escalation_recommended is False


def test_normal_priority_item_is_p2():
    result = evaluate_priority(
        make_request(
            urgency=2,
            importance=2,
            consequence=2,
        ),
        now=NOW,
    )

    assert result.priority == PriorityLevel.P2


def test_high_priority_item_is_p1():
    result = evaluate_priority(
        make_request(
            urgency=4,
            importance=4,
            consequence=3,
        ),
        now=NOW,
    )

    assert result.priority == PriorityLevel.P1
    assert result.escalation_recommended is True
    assert result.owner_review_required is True


def test_critical_condition_produces_p0():
    result = evaluate_priority(
        make_request(
            urgency=4,
            importance=0,
            consequence=5,
        ),
        now=NOW,
    )

    assert result.priority == PriorityLevel.P0


def test_deadline_within_fifteen_minutes():
    result = evaluate_priority(
        make_request(
            urgency=0,
            importance=0,
            consequence=0,
            deadline_at=NOW + timedelta(minutes=10),
        ),
        now=NOW,
    )

    assert result.score == 15
    assert result.deadline_status == (
        "Deadline is within 15 minutes."
    )


def test_deadline_within_one_hour():
    result = evaluate_priority(
        make_request(
            deadline_at=NOW + timedelta(minutes=30),
        ),
        now=NOW,
    )

    assert result.factors[-1].value == 4


def test_deadline_within_twenty_four_hours():
    result = evaluate_priority(
        make_request(
            deadline_at=NOW + timedelta(hours=12),
        ),
        now=NOW,
    )

    assert result.factors[-1].value == 3


def test_deadline_within_seventy_two_hours():
    result = evaluate_priority(
        make_request(
            deadline_at=NOW + timedelta(hours=48),
        ),
        now=NOW,
    )

    assert result.factors[-1].value == 2


def test_expired_deadline_is_identified():
    result = evaluate_priority(
        make_request(
            deadline_at=NOW - timedelta(hours=1),
        ),
        now=NOW,
    )

    assert result.deadline_status == (
        "Deadline has expired or is due now."
    )


def test_missing_deadline_adds_no_score():
    result = evaluate_priority(
        make_request(),
        now=NOW,
    )

    assert result.factors[-1].value == 0
    assert result.factors[-1].contribution == 0


def test_confidence_uses_reliability_and_evidence():
    result = evaluate_priority(
        make_request(
            source_reliability=4,
            evidence=[
                "Confirmed deadline",
                "Owner supplied details",
            ],
        ),
        now=NOW,
    )

    assert result.confidence == 90


def test_low_confidence_is_explicit():
    result = evaluate_priority(
        make_request(
            source_reliability=0,
            evidence=[],
        ),
        now=NOW,
    )

    assert result.confidence == 0
    assert "Limited" in result.confidence_explanation


def test_financial_sensitivity_requires_review():
    result = evaluate_priority(
        make_request(
            sensitivity=SensitivityLevel.FINANCIAL,
        ),
        now=NOW,
    )

    assert result.owner_review_required is True


def test_safety_sensitivity_recommends_escalation():
    result = evaluate_priority(
        make_request(
            urgency=1,
            importance=1,
            consequence=4,
            sensitivity=SensitivityLevel.SAFETY,
        ),
        now=NOW,
    )

    assert result.escalation_recommended is True
    assert result.priority != PriorityLevel.P0


def test_naive_deadline_is_rejected():
    with pytest.raises(ValidationError):
        make_request(
            deadline_at=datetime(2026, 12, 3, 13, 0),
        )


def test_out_of_range_urgency_is_rejected():
    with pytest.raises(ValidationError):
        make_request(urgency=6)


def test_negative_importance_is_rejected():
    with pytest.raises(ValidationError):
        make_request(importance=-1)


def test_unknown_request_fields_are_rejected():
    with pytest.raises(ValidationError):
        make_request(owner_verified=True)


def test_empty_evidence_is_rejected():
    with pytest.raises(ValidationError):
        make_request(evidence=["   "])


def test_evaluation_time_must_be_timezone_aware():
    with pytest.raises(ValueError):
        evaluate_priority(
            make_request(),
            now=datetime(2026, 12, 3, 12, 0),
        )


def test_decision_is_reproducible():
    request = make_request(
        urgency=3,
        importance=4,
        consequence=2,
    )

    first = evaluate_priority(request, now=NOW)
    second = evaluate_priority(request, now=NOW)

    assert first.priority == second.priority
    assert first.score == second.score
    assert first.confidence == second.confidence
    assert first.reasoning == second.reasoning
    assert first.factors == second.factors