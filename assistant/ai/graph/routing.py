"""Conditional edge functions: plain functions over the state (contracts/ai.md, Edges and
Pre-router). Each *_PATHS list is the full target list of that edge, so the drawn graph has
exactly the contract edges. T-09 and T-10 refine the bodies, not the targets."""

import re

from ai.graph.state import ConvState
from ai.replies import CONSENT_TEXT

# Pre-router word lists (contracts/ai.md, Pre-router). Whole-text match after `normalized`.
YES_WORDS = frozenset({
    "confirm", "yes", "ok", "okay", "y", "yes please", "sure", "go ahead", "sure go ahead",
    "yes go ahead", "proceed", "do it", "confirm payment",
})  # fmt: skip
NO_WORDS = frozenset({"cancel", "no", "stop", "n", "nope", "no thanks", "dont"})
STOP_WORDS = frozenset({"cancel", "stop"})  # the PIN step: only these leave it
CHANGE_AMOUNT = "change amount"  # the confirmation chip text, normalised
_PUNCT = re.compile(r"[.,!]")
_SPACES = re.compile(r"\s+")
_NUMBER = re.compile(r"^\d{11}$")

DISPATCH_TARGETS: dict[str, str] = {
    "start_action": "start_or_switch",
    "update_details": "fill_slots",
    "answer_yes_no": "apply_yes_no",
    "cancel_action": "cancel",
    "show_balance": "read_only",
    "show_transactions": "read_only",
    "show_help": "help",
    "ask_clarification": "clarify",
}

PRE_ROUTE_PATHS = ["interpret", "apply_yes_no", "fill_slots", "reply"]
DISPATCH_PATHS = [
    "start_or_switch", "fill_slots", "apply_yes_no", "cancel", "read_only", "help", "clarify",
    "reply",
]  # fmt: skip
AFTER_HANDLER_PATHS = ["dispatch", "next_queued", "reply"]
START_OR_SWITCH_PATHS = ["fill_slots", "reply"]
APPLY_YES_NO_PATHS = ["start_or_switch", "cancel", "reply", "await_confirmation"]
FILL_SLOTS_PATHS = ["decide_confirm", "cancel", "dispatch"]
DECIDE_CONFIRM_PATHS = ["await_confirmation", "prepare_pin"]
AWAIT_CONFIRMATION_PATHS = [
    "prepare_pin", "cancel", "fill_slots", "interpret", "await_confirmation",
]  # fmt: skip
AWAIT_PIN_PATHS = ["execute", "cancel", "await_pin"]
FINISH_PATHS = ["await_pin", "cancel", "next_queued"]
NEXT_QUEUED_PATHS = ["start_or_switch", "reply"]

INVALID_STREAK_LIMIT = 3


def normalized(text: str) -> str:
    """Lowercase, trim, remove `.` `,` `!`, collapse spaces (contracts/ai.md, Pre-router)."""
    return _SPACES.sub(" ", _PUNCT.sub("", text.lower())).strip()


def is_pick(state: ConvState) -> bool:
    text = state["user_text"].strip()
    if _NUMBER.match(text):
        return True
    return any(text.lower() == str(c.get("name", "")).lower() for c in state["choices"])


def route_pre_route(state: ConvState) -> str:
    phase = state["phase"]
    word = normalized(state["user_text"])
    if phase == "awaiting_switch" and word in YES_WORDS | NO_WORDS:
        return "apply_yes_no"
    if phase == "awaiting_choice" and is_pick(state):
        return "fill_slots"
    if phase == "awaiting_pin":  # only reached when no await_pin interrupt is pending
        return "reply"
    return "interpret"


RESUMABLE_PHASES = ("collecting", "awaiting_choice", "awaiting_confirmation")


def needs_resume(state: ConvState) -> bool:
    """An action is active and this run has not asked its pending question yet (fill_slots
    and decide_confirm add a `progress` part). Confirmation must re-enter its interrupt."""
    return (
        state["action"] is not None
        and state["phase"] in RESUMABLE_PHASES
        and not any(p.get("kind") == "progress" for p in state["turn"])
    )


def route_dispatch(state: ConvState) -> str:
    if state["intents"]:
        return DISPATCH_TARGETS[state["intents"][0]["name"]]
    if needs_resume(state):
        return "fill_slots"  # no new detail: repeats the pending question or summary
    return "reply" if state["turn"] else "clarify"


def route_after_handler(state: ConvState) -> str:
    if state["intents"] or needs_resume(state):
        return "dispatch"
    if state["queue"] and state["action"] is None:
        return "next_queued"
    return "reply"


def route_start_or_switch(state: ConvState) -> str:
    if state["action"] is not None and state["phase"] != "awaiting_switch":
        return "fill_slots"
    return "reply"


def is_consent_reprompt(state: ConvState) -> bool:
    """apply_yes_no answered a model yes at the summary with the consent re-prompt."""
    return state["phase"] == "awaiting_confirmation" and any(
        p.get("kind") == "message" and p.get("text") == CONSENT_TEXT for p in state["turn"]
    )


def route_apply_yes_no(state: ConvState) -> str:
    """Never to prepare_pin: a model yes is not consent to pay (H-001)."""
    intents = state["intents"]
    if intents and intents[0]["name"] == "cancel_action":
        return "cancel"
    if is_consent_reprompt(state):
        return "await_confirmation"  # wait again for the Confirm chip or a confirm word
    if state["held_action"] is not None and state["phase"] != "awaiting_switch":
        return "start_or_switch"  # switch accepted: start the held action
    if state["action"] is not None and state["phase"] in RESUMABLE_PHASES:
        return "start_or_switch"  # passes through to fill_slots: repeat the pending question
    return "reply"


def route_fill_slots(state: ConvState) -> str:
    if state["invalid_streak"] >= INVALID_STREAK_LIMIT:
        return "cancel"
    if state["action"] is not None and state["phase"] not in ("collecting", "awaiting_choice"):
        return "decide_confirm"
    return "dispatch"


def route_decide_confirm(state: ConvState) -> str:
    return "prepare_pin" if state["auto_approve"] else "await_confirmation"


def route_finish(state: ConvState) -> str:
    if state["phase"] == "awaiting_pin" and state["tries_left"] > 0:
        return "await_pin"
    if state["action"] is not None:
        return "cancel"
    return "next_queued"


def route_next_queued(state: ConvState) -> str:
    if state["intents"] and state["intents"][0]["name"] == "start_action":
        return "start_or_switch"
    return "reply"
