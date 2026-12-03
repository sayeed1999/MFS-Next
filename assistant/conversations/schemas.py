"""Request and response shapes of the conversation endpoints (contracts/api.md, Conversations)."""

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PIN_PATTERN = re.compile(r"^[0-9]{5}$")
MAX_TEXT = 500


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StartConversationRequest(_Body):
    customer_id: str = Field(min_length=1)


class MessageRequest(_Body):
    text: str

    @field_validator("text")
    @classmethod
    def _trimmed_length(cls, value: str) -> str:
        text = value.strip()
        if not 1 <= len(text) <= MAX_TEXT:
            raise ValueError(f"text must be 1 to {MAX_TEXT} characters after trimming")
        return text


class PinRequest(_Body):
    pin: str

    @field_validator("pin")
    @classmethod
    def _five_digits(cls, value: str) -> str:
        # The message never echoes the value.
        if not PIN_PATTERN.match(value):
            raise ValueError("pin must be exactly 5 digits")
        return value


class Step(BaseModel):
    key: Literal["receiver", "agent_number", "phone_number", "amount", "confirm"]
    label: str
    done: bool


class Progress(BaseModel):
    action: Literal["send_money", "cash_out", "mobile_recharge"]
    steps: list[Step]


class ChatMessage(BaseModel):
    id: str
    text: str
    card: dict[str, Any] | None


class ChatReply(BaseModel):
    conversation_id: str
    state: Literal[
        "idle",
        "collecting",
        "awaiting_choice",
        "awaiting_confirmation",
        "awaiting_switch",
        "awaiting_pin",
    ]
    input_mode: Literal["text", "pin"]
    balance_poisha: int
    messages: list[ChatMessage]
    suggestions: list[str]
    progress: Progress | None
