
from pydantic import BaseModel, ConfigDict, Field


class NormalizedWhatsAppMessage(BaseModel):
    """Internal representation of an incoming WhatsApp message."""

    model_config = ConfigDict(extra="forbid")

    message_id: str = Field(min_length=1)
    sender_id: str = Field(min_length=1)
    timestamp: str = Field(min_length=1)
    message_type: str = Field(min_length=1)
    text: str | None = None
    phone_number_id: str | None = None
