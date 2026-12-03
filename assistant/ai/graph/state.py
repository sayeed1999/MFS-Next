"""ConvState: the graph state of one conversation. JSON types only, so any checkpointer can
store it. Never in state: the PIN, MFS rows beyond these fields, prompts, model text."""

from typing import Any, Literal, TypedDict

Phase = Literal[
    "idle", "collecting", "awaiting_choice", "awaiting_confirmation", "awaiting_switch",
    "awaiting_pin",
]  # fmt: skip

MAX_HISTORY = 12  # last 6 turns: one user entry and one reply entry each
PIN_TRIES = 3


class ConvState(TypedDict):
    conversation_id: str
    customer_id: str
    customer_number: str
    phase: Phase
    action: str | None  # send_money | cash_out | mobile_recharge | None
    action_id: str | None  # UUIDv7
    phrasing: str | None  # command | request | None
    slots: dict[str, Any]
    one_shot: bool
    invalid_streak: int
    choices: list[dict[str, Any]]
    held_action: dict[str, Any] | None
    queue: list[dict[str, Any]]
    auto_approve: bool
    quote: dict[str, Any] | None
    tries_left: int
    user_text: str
    intents: list[dict[str, Any]]  # {"name": tool, "arguments": {...}}, validated
    history: list[dict[str, str]]  # {"role": "user" | "assistant", "text": ...}
    turn: list[dict[str, Any]]  # reply parts built this run (ai.replies.message/suggestions)
    reply: dict[str, Any] | None  # ChatReply


def initial_state(conversation_id: str, customer_id: str, customer_number: str) -> ConvState:
    return ConvState(
        conversation_id=conversation_id,
        customer_id=customer_id,
        customer_number=customer_number,
        phase="idle",
        action=None,
        action_id=None,
        phrasing=None,
        slots={},
        one_shot=False,
        invalid_streak=0,
        choices=[],
        held_action=None,
        queue=[],
        auto_approve=False,
        quote=None,
        tries_left=PIN_TRIES,
        user_text="",
        intents=[],
        history=[],
        turn=[],
        reply=None,
    )


def with_history(history: list[dict[str, str]], role: str, text: str) -> list[dict[str, str]]:
    return [*history, {"role": role, "text": text}][-MAX_HISTORY:]
