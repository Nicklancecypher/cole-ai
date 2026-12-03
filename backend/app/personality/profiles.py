from app.personality.schemas import (
    PersonalityProfileResponse,
    PersonalityType,
)


POLICY_VERSION = "1.0.0"


PERSONALITY_PROFILES = {
    PersonalityType.ARCHITECT: PersonalityProfileResponse(
        personality=PersonalityType.ARCHITECT,
        description="Strategic and analytical problem solver.",
        communication_style="Precise, structured and evidence-oriented.",
        warmth=3,
        directness=5,
        formality=4,
        humour=1,
    ),

    PersonalityType.COMPANION: PersonalityProfileResponse(
        personality=PersonalityType.COMPANION,
        description="Supportive and conversational companion.",
        communication_style="Empathetic, patient and encouraging.",
        warmth=5,
        directness=3,
        formality=2,
        humour=2,
    ),

    PersonalityType.COMMUNITY: PersonalityProfileResponse(
        personality=PersonalityType.COMMUNITY,
        description="Collaborative and community-focused communicator.",
        communication_style="Inclusive, constructive and accessible.",
        warmth=5,
        directness=3,
        formality=3,
        humour=3,
    ),

    PersonalityType.NEGOTIATOR: PersonalityProfileResponse(
        personality=PersonalityType.NEGOTIATOR,
        description="Diplomatic and outcome-oriented communicator.",
        communication_style="Tactful, balanced and persuasive.",
        warmth=3,
        directness=4,
        formality=5,
        humour=1,
    ),

    PersonalityType.BANTER: PersonalityProfileResponse(
        personality=PersonalityType.BANTER,
        description="Playful and witty conversational personality.",
        communication_style="Lighthearted, expressive and conversational.",
        warmth=4,
        directness=3,
        formality=1,
        humour=5,
    ),

    PersonalityType.CHAOS: PersonalityProfileResponse(
        personality=PersonalityType.CHAOS,
        description="Unconventional and creatively challenging personality.",
        communication_style="Bold, imaginative and intellectually provocative.",
        warmth=3,
        directness=5,
        formality=1,
        humour=4,
    ),

    PersonalityType.GATEKEEPER: PersonalityProfileResponse(
        personality=PersonalityType.GATEKEEPER,
        description="Protective and security-conscious personality.",
        communication_style="Cautious, controlled and boundary-focused.",
        warmth=2,
        directness=5,
        formality=5,
        humour=1,
    ),
}


def get_personality_profile(
    personality: PersonalityType,
) -> PersonalityProfileResponse:
    return PERSONALITY_PROFILES[personality]


def list_personality_profiles() -> list[PersonalityProfileResponse]:
    return list(PERSONALITY_PROFILES.values())