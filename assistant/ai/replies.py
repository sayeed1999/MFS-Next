"""Reply templates and the ChatReply builder. All user-facing text is written here."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from ai.store import Conversation

DHAKA = timezone(timedelta(hours=6))

REJECTED_TEXT = (
    "I can't do that. I can check your balance, send money, cash out, or recharge a phone."
)
UNCLEAR_TEXT = "Sorry, I didn't get that. Could you rephrase?"
OUT_OF_SCOPE_TEXT = (
    "I can't do that yet. I can check your balance, send money, cash out, or recharge a phone."
)
GREETING_TEXT = "Hi! Here is what I can do."
CAPABILITIES_TEXT = "Here is what I can do."
NO_TRANSACTIONS_TEXT = "You have no transactions yet."
CAP_TEXT = "Showing the last 10, the most I can show."
PIN_HINT_TEXT = "Please enter your PIN in the PIN pad, or say cancel."
NOT_IMPLEMENTED_TEXT = "Sorry, I can't do that just yet."

HELP_ACTIONS = [
    ("view_balance", "Check balance", "What's my balance?"),
    ("send_money", "Send money", "Send 50tk to Rafiq"),
    ("cash_out", "Cash out", "Cash out 1000"),
    ("mobile_recharge", "Mobile recharge", "Recharge 50 to 01712345678"),
]
ACTION_PHRASES = {
    "send_money": ("send money", "Send money"),
    "cash_out": ("cash out", "Cash out"),
    "mobile_recharge": ("recharge a phone", "Recharge a phone"),
    "view_balance": ("check your balance", "Check my balance"),
}


def taka(poisha: int) -> str:
    whole, frac = divmod(poisha, 100)
    return f"{whole:,}.{frac:02d} tk" if frac else f"{whole:,} tk"


def now_iso() -> str:
    return datetime.now(DHAKA).isoformat(timespec="seconds")


def help_card() -> dict[str, Any]:
    return {
        "type": "help",
        "actions": [{"action": a, "label": lbl, "example": ex} for a, lbl, ex in HELP_ACTIONS],
    }


def balance_card(balance_poisha: int) -> dict[str, Any]:
    return {"type": "balance", "balance_poisha": balance_poisha, "checked_at": now_iso()}


def transactions_card(items: list[dict[str, Any]], requested: int, capped: bool) -> dict[str, Any]:
    return {"type": "transactions", "items": items, "requested": requested, "capped": capped}


def clarification_text(candidates: list[str]) -> str:
    phrases = [ACTION_PHRASES[c][0] for c in candidates]
    if len(phrases) == 2:
        return f"Do you want to {phrases[0]} or {phrases[1]}?"
    return f"Do you want to {', '.join(phrases[:-1])}, or {phrases[-1]}?"


class ReplyBuilder:
    def __init__(self) -> None:
        self.messages: list[dict[str, Any]] = []
        self.suggestions: list[str] = []

    def add(self, text: str, card: dict[str, Any] | None = None) -> None:
        self.messages.append({"id": uuid.uuid4().hex, "text": text, "card": card})

    def text(self) -> str:
        return " ".join(m["text"] for m in self.messages)

    def build(self, conv: Conversation, balance_poisha: int) -> dict[str, Any]:
        return {
            "conversation_id": conv.id,
            "state": conv.state,
            "input_mode": "pin" if conv.state == "awaiting_pin" else "text",
            "balance_poisha": balance_poisha,
            "messages": self.messages,
            "suggestions": self.suggestions[:4],
            "progress": None,
        }
