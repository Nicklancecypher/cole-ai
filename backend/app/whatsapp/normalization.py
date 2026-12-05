
from app.whatsapp.schemas import NormalizedWhatsAppMessage


def normalize_whatsapp_payload(
    payload: object,
) -> list[NormalizedWhatsAppMessage]:
    """Extract incoming messages from a verified Meta webhook payload.

    Status notifications are valid webhook events but are not incoming
    messages, so they produce no normalized message records.
    """

    if not isinstance(payload, dict):
        raise ValueError("Webhook payload must be a JSON object.")

    entries = payload.get("entry")

    if not isinstance(entries, list):
        raise ValueError("Webhook payload must contain an entry list.")

    normalized_messages: list[NormalizedWhatsAppMessage] = []

    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Webhook entry must be an object.")

        changes = entry.get("changes", [])

        if not isinstance(changes, list):
            raise ValueError("Webhook changes must be a list.")

        for change in changes:
            if not isinstance(change, dict):
                raise ValueError("Webhook change must be an object.")

            value = change.get("value", {})

            if not isinstance(value, dict):
                raise ValueError("Webhook change value must be an object.")

            metadata = value.get("metadata", {})

            if not isinstance(metadata, dict):
                raise ValueError("Webhook metadata must be an object.")

            phone_number_id = metadata.get("phone_number_id")

            if not isinstance(phone_number_id, str):
                phone_number_id = None

            messages = value.get("messages", [])

            if not isinstance(messages, list):
                raise ValueError("Webhook messages must be a list.")

            for message in messages:
                if not isinstance(message, dict):
                    raise ValueError("Webhook message must be an object.")

                message_id = message.get("id")
                sender_id = message.get("from")
                timestamp = message.get("timestamp")
                message_type = message.get("type")

                required_fields = {
                    "id": message_id,
                    "from": sender_id,
                    "timestamp": timestamp,
                    "type": message_type,
                }

                for field_name, field_value in required_fields.items():
                    if not isinstance(field_value, str) or not field_value:
                        raise ValueError(
                            f"Webhook message has an invalid {field_name}."
                        )

                text_content = None

                if message_type == "text":
                    text_object = message.get("text")

                    if not isinstance(text_object, dict):
                        raise ValueError(
                            "Text message must contain a text object."
                        )

                    body = text_object.get("body")

                    if not isinstance(body, str):
                        raise ValueError(
                            "Text message body must be a string."
                        )

                    text_content = body

                normalized_messages.append(
                    NormalizedWhatsAppMessage(
                        message_id=message_id,
                        sender_id=sender_id,
                        timestamp=timestamp,
                        message_type=message_type,
                        text=text_content,
                        phone_number_id=phone_number_id,
                    )
                )

    return normalized_messages
