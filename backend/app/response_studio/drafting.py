from app.personality.engine import INTENT_STRATEGIES
from app.personality.profiles import (
    POLICY_VERSION,
    get_personality_profile,
)
from app.personality.schemas import (
    PersonalityType,
    ResponseIntent,
    ResponseSensitivity,
)


GENERATION_METHOD = "metadata_template_v1"


def generate_draft_text(
    *,
    contact_name: str,
    personality: PersonalityType,
    intent: ResponseIntent,
    sensitivity: ResponseSensitivity,
    objective: str,
    owner_instruction: str | None = None,
) -> str:
    """
    Produce a deterministic working-draft scaffold.

    This function deliberately does not consume inbound message content,
    conversation transcripts, or unverified interaction data.

    Owner instructions remain internal metadata and are never inserted
    into recipient-facing draft text.
    """

    intent_openings = {
        ResponseIntent.INFORM:
            "I wanted to share the following with you.",
        ResponseIntent.ADVISE:
            "I'd like to offer a recommendation for your consideration.",
        ResponseIntent.QUESTION:
            "I'd like to clarify something with you.",
        ResponseIntent.CHALLENGE:
            "I'd like to respectfully examine one point.",
        ResponseIntent.ACKNOWLEDGE:
            "Thank you for your communication.",
        ResponseIntent.DECLINE:
            "Thank you for considering me.",
    }

    sections = [
        f"Hello {contact_name},",
        "",
        intent_openings[intent],
        "",
        objective,
        "",
        (
            "[Review this working draft. Add only verified details, "
            "confirm the intended meaning, and remove this review "
            "instruction before using the text.]"
        ),
    ]

    return "\n".join(sections)


def get_drafting_metadata(
    *,
    personality: PersonalityType,
    intent: ResponseIntent,
) -> dict:
    profile = get_personality_profile(personality)

    return {
        "generation_method": GENERATION_METHOD,
        "policy_version": POLICY_VERSION,
        "communication_style": profile.communication_style,
        "strategy": INTENT_STRATEGIES[intent],
    }
