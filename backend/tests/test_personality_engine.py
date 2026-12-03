import pytest

from app.personality.engine import evaluate_response_plan
from app.personality.profiles import (
    get_personality_profile,
    list_personality_profiles,
)

from app.personality.schemas import (
    PersonalityType,
    ResponseIntent,
    ResponsePlanRequest,
    ResponseSensitivity,
    ResponseStatus,
)


def test_all_seven_personality_profiles_exist():
    profiles = list_personality_profiles()

    assert len(profiles) == 7


@pytest.mark.parametrize(
    "personality",
    list(PersonalityType),
)
def test_every_personality_has_valid_tone(personality):
    profile = get_personality_profile(personality)

    assert 1 <= profile.warmth <= 5
    assert 1 <= profile.directness <= 5
    assert 1 <= profile.formality <= 5
    assert 1 <= profile.humour <= 5


@pytest.mark.parametrize(
    "intent",
    list(ResponseIntent),
)
def test_all_response_intents_have_strategy(intent):
    request = ResponsePlanRequest(
        message="Please respond to this message.",
        intent=intent,
    )

    result = evaluate_response_plan(request)

    assert result.strategy
    assert result.status == ResponseStatus.READY


def test_architect_profile_is_direct():
    profile = get_personality_profile(
        PersonalityType.ARCHITECT
    )

    assert profile.directness == 5


def test_companion_profile_is_warm():
    profile = get_personality_profile(
        PersonalityType.COMPANION
    )

    assert profile.warmth == 5


def test_banter_profile_uses_humour():
    profile = get_personality_profile(
        PersonalityType.BANTER
    )

    assert profile.humour == 5


def test_chaos_profile_includes_safety_constraint():
    request = ResponsePlanRequest(
        message="Explore an unconventional solution.",
        personality=PersonalityType.CHAOS,
    )

    result = evaluate_response_plan(request)

    assert any(
        "safe" in item.lower()
        for item in result.response_guidance
    )


@pytest.mark.parametrize(
    "sensitivity",
    list(ResponseSensitivity),
)
def test_sensitive_communication_requires_review(sensitivity):
    request = ResponsePlanRequest(
        message="Please handle this carefully.",
        sensitivity=sensitivity,
    )

    result = evaluate_response_plan(request)

    if sensitivity == ResponseSensitivity.NORMAL:
        assert result.owner_review_required is False
    else:
        assert result.owner_review_required is True
        assert result.status == ResponseStatus.REVIEW_REQUIRED


def test_personality_cannot_authorize_automatic_response():
    for personality in PersonalityType:
        request = ResponsePlanRequest(
            message="Hello.",
            personality=personality,
        )

        result = evaluate_response_plan(request)

        assert result.automatic_response_allowed is False
        assert result.execution_authorized is False


def test_personality_cannot_override_sensitive_review():
    request = ResponsePlanRequest(
        message="Handle this financial matter.",
        personality=PersonalityType.CHAOS,
        sensitivity=ResponseSensitivity.FINANCIAL,
    )

    result = evaluate_response_plan(request)

    assert result.owner_review_required is True
    assert result.status == ResponseStatus.REVIEW_REQUIRED


def test_owner_instruction_is_included_as_guidance():
    request = ResponsePlanRequest(
        message="Prepare a response.",
        owner_instruction="Keep the response concise.",
    )

    result = evaluate_response_plan(request)

    assert any(
        "owner" in item.lower()
        for item in result.response_guidance
    )


def test_empty_message_is_rejected():
    with pytest.raises(ValueError):
        ResponsePlanRequest(message="   ")


def test_client_cannot_supply_execution_permissions():
    with pytest.raises(ValueError):
        ResponsePlanRequest(
            message="Hello.",
            execution_authorized=True,
        )


def test_client_cannot_supply_owner_review_decision():
    with pytest.raises(ValueError):
        ResponsePlanRequest(
            message="Hello.",
            owner_review_required=False,
        )


def test_response_plan_has_policy_version():
    request = ResponsePlanRequest(
        message="Hello.",
    )

    result = evaluate_response_plan(request)

    assert result.policy_version == "1.0.0"