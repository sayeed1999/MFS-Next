"""Reply templates and the ChatReply builder. All user-facing text is written here."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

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
NOT_IMPLEMENTED_TEXT = "That isn't available yet."

# Action flows (contracts/ai.md, Flow rules)
ACTION_LABELS = {
    "send_money": "Send money",
    "cash_out": "Cash out",
    "mobile_recharge": "Mobile recharge",
}
QUESTIONS = {
    "receiver": "To whom? Type a name or number.",
    "agent": "Which agent? Type the agent number.",
    "phone_number": "Which number should I recharge?",
    "amount": "How much?",
}
AMOUNT_CHIPS = {
    "send_money": (50, 100, 500),
    "cash_out": (500, 1000, 2000),
    "mobile_recharge": (20, 50, 100),
}
CANCEL_CHIP = "Cancel"
INVALID_NUMBER_TEXT = "That number is not valid. It must be 11 digits starting with 01."
NO_ACCOUNT_TEXT = "This receiver has no bkash account"
SELF_SEND_TEXT = "You can't send money to yourself."
NOT_AN_AGENT_TEXT = "That number is a customer, not an agent. Try Send money instead."
AGENT_NOT_FOUND_TEXT = "Agent not found."
PHONE_INVALID_TEXT = "That number is not valid."
WHOLE_TAKA_TEXT = "Whole taka only."
MATCHES_TEXT = "I found more than one. Which one do you mean?"
CONFIRM_TEXT = "Should I confirm the payment?"
CONFIRM_CHIPS = ("Confirm", "Change amount", "Cancel")
CONSENT_TEXT = 'To confirm the payment, tap Confirm or type "confirm".'
PIN_REQUEST_TEXT = "Please enter your PIN in the PIN pad to authorise the payment."
SWITCH_CHIPS = ("Yes", "No")
PLAN_PREFIX = "I'll do these one at a time: "
CANCELLED_USER_TEXT = "Cancelled. Nothing was sent."
PLAN_LABELS = {"show_balance": "Check your balance", "show_transactions": "Show transactions"}
PIN_WRONG_TEXT = "That PIN is wrong."
PROCESSING_TEXT = "Processing your payment."
RECEIPT_TEXT = "Payment done. Here is your receipt."
EXECUTE_FAILED_TEXTS = {
    "INSUFFICIENT_BALANCE": "Your balance is too low for this payment now.",
    "RECEIVER_NOT_FOUND": "The receiver has no bkash account.",
    "SELF_TRANSFER": "You can't send money to yourself.",
    "AGENT_NOT_FOUND": "Agent not found.",
    "NOT_AN_AGENT": "That number is a customer, not an agent.",
    "INVALID_PHONE": "That number is not valid.",
    "AMOUNT_OUT_OF_RANGE": "The amount is outside the limits for this action.",
}
EXECUTE_FAILED_DEFAULT = "The payment could not be processed."
PROGRESS_KEYS = {
    "receiver": ("receiver", "Receiver"),
    "agent": ("agent_number", "Agent"),
    "phone_number": ("phone_number", "Number"),
    "amount": ("amount", "Amount"),
}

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


def limit_taka(poisha: int) -> str:
    return f"{poisha // 100:,}tk"


def amount_chips(action: str) -> list[str]:
    return [f"\u09f3{n}" for n in AMOUNT_CHIPS[action]]


def amount_range_text(action: str, min_poisha: int, max_poisha: int) -> str:
    return (
        f"{ACTION_LABELS[action]} must be between {limit_taka(min_poisha)} and "
        f"{limit_taka(max_poisha)} per transaction."
    )


def low_balance_text(balance_poisha: int) -> str:
    return f"Your balance is too low ({taka(balance_poisha)}). Try a smaller amount, or say cancel."


def got_it_text(name: str | None, number: str, operator: str | None) -> str:
    who = f"{name} ({number})" if name else number
    return f"Got it, {who}{f', {operator}' if operator else ''}."


def switch_text(current: str, new: str) -> str:
    return (
        f"You're in the middle of {ACTION_LABELS[current]}. Drop it and start {ACTION_LABELS[new]}?"
    )


def keep_going_text(action: str) -> str:
    return f"OK, let's continue with {ACTION_LABELS[action]}."


def plan_text(labels: list[str]) -> str:
    return PLAN_PREFIX + ", ".join(f"{i}. {label}" for i, label in enumerate(labels, 1)) + "."


def cancelled_text(action: str | None, reason: str) -> str:
    label = ACTION_LABELS.get(action or "", "the payment")
    if reason == "switched":
        return f"OK, I dropped {label}."
    if reason == "invalid_details":
        return f"That's 3 invalid details in a row, so I cancelled {label}. Nothing was sent."
    if reason == "pin_tries":
        return "Too many wrong PINs, so I cancelled the payment. Nothing was sent."
    if reason == "failed":
        return f"{label} failed. Nothing was sent."
    return CANCELLED_USER_TEXT


def auto_approve_text(action: str) -> str:
    return (
        f"Auto-approve is on for {ACTION_LABELS[action]}, so I skipped the confirm step. "
        "Your PIN is still needed."
    )


def execute_failed_text(code: str) -> str:
    return EXECUTE_FAILED_TEXTS.get(code, EXECUTE_FAILED_DEFAULT)


def processing_card(steps: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "type": "processing",
        "steps": [{"label": str(s["label"]), "status": str(s["status"])} for s in steps],
    }


def receipt_card(receipt: dict[str, Any]) -> dict[str, Any]:
    cp = receipt["counterparty"]
    return {
        "type": "receipt",
        "transaction_code": receipt["transaction_code"],
        "action": receipt["action"],
        "counterparty": {
            "name": cp.get("name"),
            "number": cp["number"],
            "operator": cp.get("operator"),
        },
        "amount_poisha": receipt["amount_poisha"],
        "fee_poisha": receipt["fee_poisha"],
        "balance_after_poisha": receipt["balance_after_poisha"],
        "created_at": receipt["created_at"],
        "auto_approved": bool(receipt["auto_approved"]),
    }


def matches_card(items: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "type": "matches",
        "items": [
            {"customer_id": i["customer_id"], "name": i["name"], "number": i["number"]}
            for i in items
        ],
    }


def no_account_card(query: str) -> dict[str, Any]:
    return {"type": "no_account", "query": query}


def summary_card(
    action: str, counterparty: dict[str, Any], amount_poisha: int, quote: dict[str, Any],
    *, confirm_skipped: bool = False,
) -> dict[str, Any]:  # fmt: skip
    return {
        "type": "summary",
        "action": action,
        "counterparty": {
            "name": counterparty.get("name"),
            "number": counterparty["number"],
            "operator": counterparty.get("operator"),
        },
        "amount_poisha": amount_poisha,
        "fee_poisha": quote["fee_poisha"],
        "total_poisha": quote["total_poisha"],
        "balance_after_poisha": quote["balance_after_poisha"],
        "confirm_skipped": confirm_skipped,
    }


def pin_request_card(tries_left: int) -> dict[str, Any]:
    return {"type": "pin_request", "tries_left": tries_left}


def cancelled_card(action: str, reason: str) -> dict[str, Any]:
    return {"type": "cancelled", "action": action, "reason": reason}


def progress(action: str | None, done: dict[str, bool], confirm_done: bool) -> dict[str, Any]:
    """One reply part: the ChatReply `progress` (None value when no action is active)."""
    if action is None:
        return {"kind": "progress", "value": None}
    steps = [
        {"key": PROGRESS_KEYS[s][0], "label": PROGRESS_KEYS[s][1], "done": bool(done.get(s))}
        for s in done
    ]
    steps.append({"key": "confirm", "label": "Confirm", "done": confirm_done})
    return {"kind": "progress", "value": {"action": action, "steps": steps}}


def message(text: str, card: dict[str, Any] | None = None) -> dict[str, Any]:
    """One reply part: a chat message (JSON only, stored in graph state `turn`)."""
    return {"kind": "message", "id": uuid.uuid4().hex, "text": text, "card": card}


def suggestions(items: list[str]) -> dict[str, Any]:
    """One reply part: suggestion chips."""
    return {"kind": "suggestions", "items": list(items)}


def turn_text(turn: list[dict[str, Any]]) -> str:
    return " ".join(p["text"] for p in turn if p["kind"] == "message")


def build_reply(
    conversation_id: str, phase: str, balance_poisha: int, turn: list[dict[str, Any]]
) -> dict[str, Any]:
    """ChatReply (contracts/api.md) from the reply parts of this run."""
    chips: list[str] = []
    progress_value: dict[str, Any] | None = None
    for part in turn:
        if part["kind"] == "suggestions":
            chips = part["items"]
        elif part["kind"] == "progress":
            progress_value = part["value"]
    return {
        "conversation_id": conversation_id,
        "state": phase,
        "input_mode": "pin" if phase == "awaiting_pin" else "text",
        "balance_poisha": balance_poisha,
        "messages": [
            {"id": p["id"], "text": p["text"], "card": p["card"]}
            for p in turn
            if p["kind"] == "message"
        ],
        "suggestions": chips[:4],
        "progress": progress_value,
    }
