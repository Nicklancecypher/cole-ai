from app.intelligence.relationships import (
    Contact,
    RelationshipType,
    evaluate_relationship,
)


def test_unverified_contact_cannot_receive_automatic_reply():
    contact = Contact(
        contact_id="contact_001",
        display_name="Unknown Person",
        phone_number="+254700000001",
        relationship=RelationshipType.INNER_CIRCLE,
        owner_verified=False,
    )

    decision = evaluate_relationship(contact)

    assert decision.relationship == RelationshipType.NEW_CONTACT
    assert decision.automatic_response_allowed is False
    assert decision.owner_review_required is True


def test_verified_friend_can_receive_automatic_reply():
    contact = Contact(
        contact_id="contact_002",
        display_name="Friend",
        phone_number="+254700000002",
        relationship=RelationshipType.FRIEND,
        owner_verified=True,
    )

    decision = evaluate_relationship(contact)

    assert decision.engagement_allowed is True
    assert decision.automatic_response_allowed is True
    assert decision.owner_review_required is False


def test_professional_requires_owner_review():
    contact = Contact(
        contact_id="contact_003",
        display_name="Professional Contact",
        phone_number="+254700000003",
        relationship=RelationshipType.PROFESSIONAL,
        owner_verified=True,
    )

    decision = evaluate_relationship(contact)

    assert decision.engagement_allowed is True
    assert decision.automatic_response_allowed is False
    assert decision.owner_review_required is True


def test_restricted_contact_cannot_be_engaged_automatically():
    contact = Contact(
        contact_id="contact_004",
        display_name="Restricted Contact",
        phone_number="+254700000004",
        relationship=RelationshipType.RESTRICTED,
        owner_verified=True,
    )

    decision = evaluate_relationship(contact)

    assert decision.engagement_allowed is False
    assert decision.automatic_response_allowed is False
    assert decision.owner_review_required is True


def test_no_contact_protocol_prohibits_engagement():
    contact = Contact(
        contact_id="contact_005",
        display_name="No Contact",
        phone_number="+254700000005",
        relationship=RelationshipType.NO_CONTACT,
        owner_verified=True,
    )

    decision = evaluate_relationship(contact)

    assert decision.engagement_allowed is False
    assert decision.automatic_response_allowed is False
    assert decision.owner_review_required is True
    assert "No Contact Protocol" in decision.reason