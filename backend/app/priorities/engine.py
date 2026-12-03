from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.intelligence.relationships import RelationshipDecision

from app.priorities.rules import (
    CRITICAL_CONDITION,
    ESCALATION_SENSITIVITIES,
    POLICY_VERSION,
    PRIORITY_THRESHOLDS,
    REVIEW_SENSITIVITIES,
    WEIGHTS,
)

from app.priorities.schemas import (
    PriorityAssessmentRequest,
    PriorityAssessmentResponse,
    PriorityFactor,
    PriorityLevel,
)


def evaluate_deadline(
    deadline_at: datetime | None,
    now: datetime,
) -> tuple[int, str]:

    if deadline_at is None:
        return 0, "No deadline supplied."

    if deadline_at <= now:
        return 5, "Deadline has expired or is due now."

    remaining = deadline_at - now

    if remaining <= timedelta(minutes=15):
        return 5, "Deadline is within 15 minutes."

    if remaining <= timedelta(hours=1):
        return 4, "Deadline is within one hour."

    if remaining <= timedelta(hours=24):
        return 3, "Deadline is within 24 hours."

    if remaining <= timedelta(hours=72):
        return 2, "Deadline is within 72 hours."

    return 1, "Deadline is more than 72 hours away."


def classify_priority(
    score: int,
    urgency: int,
    consequence: int,
) -> PriorityLevel:

    critical = (
        urgency >= CRITICAL_CONDITION["minimum_urgency"]
        and consequence >= CRITICAL_CONDITION["minimum_consequence"]
    )

    if critical or score >= PRIORITY_THRESHOLDS["p0"]:
        return PriorityLevel.P0

    if score >= PRIORITY_THRESHOLDS["p1"]:
        return PriorityLevel.P1

    if score >= PRIORITY_THRESHOLDS["p2"]:
        return PriorityLevel.P2

    return PriorityLevel.P3


def calculate_confidence(
    source_reliability: int,
    evidence_count: int,
) -> tuple[int, str]:

    confidence = min(
        100,
        source_reliability * 20
        + min(evidence_count, 3) * 5,
    )

    if confidence >= 80:
        explanation = (
            "Strong declared source reliability and supporting evidence."
        )
    elif confidence >= 50:
        explanation = (
            "Moderate supporting information; verification may help."
        )
    else:
        explanation = (
            "Limited supporting information; treat this assessment cautiously."
        )

    return confidence, explanation


def evaluate_priority(
    data: PriorityAssessmentRequest,
    relationship_decision: RelationshipDecision | None = None,
    now: datetime | None = None,
) -> PriorityAssessmentResponse:

    now = now or datetime.now(timezone.utc)

    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError(
            "Assessment time must be timezone-aware."
        )

    deadline_value, deadline_explanation = evaluate_deadline(
        data.deadline_at,
        now,
    )

    factor_values = {
        "urgency": data.urgency,
        "importance": data.importance,
        "consequence": data.consequence,
        "deadline": deadline_value,
    }

    factor_explanations = {
        "urgency": (
            f"Urgency assessed at {data.urgency} out of 5."
        ),
        "importance": (
            f"Importance assessed at {data.importance} out of 5."
        ),
        "consequence": (
            f"Potential consequence assessed at "
            f"{data.consequence} out of 5."
        ),
        "deadline": deadline_explanation,
    }

    factors = []
    score = 0

    for name, value in factor_values.items():
        weight = WEIGHTS[name]
        contribution = value * weight
        score += contribution

        factors.append(
            PriorityFactor(
                name=name,
                value=value,
                weight=weight,
                contribution=contribution,
                explanation=factor_explanations[name],
            )
        )

    priority = classify_priority(
        score=score,
        urgency=data.urgency,
        consequence=data.consequence,
    )

    confidence, confidence_explanation = calculate_confidence(
        source_reliability=data.source_reliability,
        evidence_count=len(data.evidence),
    )

    reasoning = [
        f"Calculated priority score: {score}/100.",
        f"Priority classification: {priority.value.upper()}.",
        factor_explanations["urgency"],
        factor_explanations["importance"],
        factor_explanations["consequence"],
        factor_explanations["deadline"],
    ]

    escalation_reasons = []

    if priority in {PriorityLevel.P0, PriorityLevel.P1}:
        escalation_reasons.append(
            f"{priority.value.upper()} priority requires owner attention."
        )

    if (
        data.sensitivity.value in ESCALATION_SENSITIVITIES
        and data.consequence >= 4
    ):
        escalation_reasons.append(
            "Sensitive safety or security matter with significant consequences."
        )

    escalation_recommended = bool(escalation_reasons)

    owner_review_required = (
        priority in {PriorityLevel.P0, PriorityLevel.P1}
        or data.sensitivity.value in REVIEW_SENSITIVITIES
    )

    relationship = None
    engagement_allowed = None
    automatic_response_allowed = None

    if relationship_decision is not None:
        relationship = relationship_decision.relationship

        engagement_allowed = (
            relationship_decision.engagement_allowed
        )

        automatic_response_allowed = (
            relationship_decision.automatic_response_allowed
        )

        owner_review_required = (
            owner_review_required
            or relationship_decision.owner_review_required
        )

        if not engagement_allowed:
            reasoning.append(
                "Relationship policy prohibits engagement regardless of priority."
            )

        if not automatic_response_allowed:
            reasoning.append(
                "Automatic response is not permitted by relationship policy."
            )

    if owner_review_required:
        reasoning.append("Owner review is required.")

    if escalation_recommended:
        reasoning.append(
            "Escalation is recommended; no notification has been sent."
        )

    return PriorityAssessmentResponse(
        assessment_id=str(uuid4()),
        item_id=data.item_id,
        summary=data.summary,
        priority=priority,
        score=score,
        confidence=confidence,
        confidence_explanation=confidence_explanation,
        sensitivity=data.sensitivity,
        assessed_at=now,
        deadline_status=deadline_explanation,
        factors=factors,
        reasoning=reasoning,
        escalation_recommended=escalation_recommended,
        escalation_reasons=escalation_reasons,
        owner_review_required=owner_review_required,
        contact_id=data.contact_id,
        relationship=relationship,
        engagement_allowed=engagement_allowed,
        automatic_response_allowed=automatic_response_allowed,
        policy_version=POLICY_VERSION,
    )