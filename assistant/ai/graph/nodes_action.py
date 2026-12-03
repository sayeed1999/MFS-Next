"""Action nodes (T-09, auto-approve T-10): start_or_switch, fill_slots, apply_yes_no, cancel, decide_confirm,
next_queued (contracts/ai.md, Flow rules). Every node returns its writes only after its MFS
calls succeeded, so an MfsUnavailable leaves the conversation state unchanged. All text comes
from ai/replies.py. await_confirmation and prepare_pin live in nodes_pay.py."""

from typing import Any

import uuid_utils

from ai import replies
from ai.graph import slots as sl
from ai.graph.deps import GraphDeps
from ai.graph.routing import INVALID_STREAK_LIMIT, NO_WORDS, YES_WORDS, normalized
from ai.graph.state import PIN_TRIES, ConvState, with_history

CANCEL_INTENT: dict[str, Any] = {"name": "cancel_action", "arguments": {}}

# Every field an action owns; reset when it ends.
IDLE_ACTION: dict[str, Any] = {
    "phase": "idle",
    "action": None,
    "action_id": None,
    "phrasing": None,
    "slots": {},
    "one_shot": False,
    "invalid_streak": 0,
    "choices": [],
    "held_action": None,
    "auto_approve": False,
    "quote": None,
    "tries_left": PIN_TRIES,
}


def _head(state: ConvState, *names: str) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    intents = state["intents"]
    if intents and intents[0]["name"] in names:
        return intents[0], intents[1:]
    return None, intents


def progress_part(action: str, slots: dict[str, Any], confirm_done: bool) -> dict[str, Any]:
    done = {s: sl.slot_filled(slots, s) for s in sl.SLOT_ORDER[action]}
    return replies.progress(action, done, confirm_done)


# start_or_switch


async def start_or_switch(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """start_action: start it, or hold it and ask to switch. No head intent and no held action:
    pass through to fill_slots, which repeats the pending question."""
    head, rest = _head(state, "start_action")
    held = state["held_action"]
    if head is None and held is not None:  # the switch was accepted (apply_yes_no)
        head = {"name": "start_action", "arguments": held["arguments"]}
        rest = state["intents"]
    if head is None:
        return {}
    args = head["arguments"]
    current = state["action"]
    if current is not None and current == args["action"]:
        # Same action again: its details are an update, not a switch.
        details = {k: v for k, v in args.items() if k in sl.DETAIL_KEYS}
        return {"intents": [{"name": "update_details", "arguments": details}, *rest]}
    if current is not None:
        hold = {"name": "start_action", "arguments": args, "phase": state["phase"]}
        turn = [
            *state["turn"],
            replies.message(replies.switch_text(current, args["action"])),
            replies.suggestions(list(replies.SWITCH_CHIPS)),
        ]
        return {"intents": rest, "held_action": hold, "phase": "awaiting_switch", "turn": turn}
    phrasing = args.get("phrasing")
    setting_on = False
    if phrasing == "command":  # auto-approve can only apply to a command (R-10)
        settings = await deps.mfs.get_settings(state["customer_id"])
        setting_on = bool(getattr(settings.auto_approve, args["action"], False))
    return {
        **IDLE_ACTION,
        "phase": "collecting",
        "action": args["action"],
        "action_id": str(uuid_utils.uuid7()),
        "phrasing": phrasing,
        "one_shot": True,
        # The customer's setting for this action, read at start; decide_confirm turns it into
        # the decision (setting on + command + one_shot).
        "auto_approve": setting_on,
        "intents": [head, *rest],  # fill_slots takes the details from it
    }


# fill_slots


async def fill_slots(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """Merge every detail given, validate in slot order, ask the first missing or invalid one."""
    action = state["action"]
    intent, rest = _head(state, "start_action", "update_details")
    if action is None:
        return {"intents": rest}
    mfs, customer_id, own = deps.mfs, state["customer_id"], state["customer_number"]
    cp = sl.COUNTERPARTY[action]
    slots = dict(state["slots"])
    choices = list(state["choices"])
    streak = state["invalid_streak"]
    quote = state["quote"]
    parts: list[dict[str, Any]] = []
    note: str | None = None
    invalid_seen = False

    details: dict[str, Any] = {}
    picked: dict[str, Any] | None = None
    if intent is not None:
        details = {k: v for k, v in intent["arguments"].items() if k in sl.DETAIL_KEYS}
    elif state["phase"] == "awaiting_choice" and choices:
        picked = sl.pick_choice(state["user_text"], choices)
        if picked is None and sl.normalize_number(state["user_text"]).isdigit():
            details = {cp: state["user_text"].strip()}

    def accept(values: dict[str, Any]) -> None:
        nonlocal note, streak
        for key in (cp, *sl.RESOLVED_KEYS):
            slots.pop(key, None)
        slots.update(values)
        streak = 0
        note = replies.got_it_text(values.get("name"), values["number"], values.get("operator"))

    def reject(check: sl.Check) -> None:
        nonlocal streak, invalid_seen
        streak += 1
        invalid_seen = True
        parts.extend(check.parts)

    # Counterparty: receiver, agent, or phone number
    own_number = action == "mobile_recharge" and details.get("use_own_number") is True
    if picked is not None:
        choices = []
        accept(sl.resolved(cp, picked["name"], picked["customer_id"], picked["name"],
                            picked["number"], None))  # fmt: skip
    elif cp in details or own_number:
        choices = []
        if action == "send_money":
            check = await sl.check_receiver(mfs, details[cp], own)
        elif action == "cash_out":
            check = await sl.check_agent(mfs, details[cp])
        else:
            check = await sl.check_phone(mfs, None if own_number else details[cp], own)
        if check.status == "valid":
            accept(check.values)
        elif check.status == "choose":
            for key in (cp, *sl.RESOLVED_KEYS):
                slots.pop(key, None)
            choices = check.choices
        else:
            for key in (cp, *sl.RESOLVED_KEYS):
                slots.pop(key, None)
            reject(check)

    # Amount (re-quoted whenever everything else is valid, so the summary is fresh)
    amount = details.get("amount")
    if amount is None and slots.get("amount_taka") is not None and slot_ready(action, slots):
        amount = slots["amount_taka"]
        fresh = False
    else:
        fresh = amount is not None
    if amount is not None:
        slots.pop("amount_taka", None)
        quote = None
        check = await sl.check_amount(mfs, customer_id, action, amount)
        if check.status == "valid":
            slots.update(check.values)
            quote = check.quote
            if fresh:
                streak = 0
        elif fresh:
            reject(check)
        else:  # the balance changed since the amount was given: ask again, no strike
            parts.extend(check.parts)
            invalid_seen = True

    turn = [*state["turn"], *parts]
    missing = sl.missing_slots(action, slots)
    started_here = intent is not None and intent["name"] == "start_action"
    if started_here:
        one_shot = not missing and not invalid_seen and picked is None
    elif intent is None and picked is None and not details:
        one_shot = state["one_shot"]
    else:
        one_shot = False
    update: dict[str, Any] = {
        "intents": rest,
        "slots": slots,
        "choices": choices,
        "invalid_streak": streak,
        "quote": quote,
        "one_shot": one_shot,
    }
    if streak >= INVALID_STREAK_LIMIT:
        return {**update, "turn": turn}  # routing: cancel (invalid_details)

    if not missing:
        return {**update, "phase": "awaiting_confirmation", "turn": turn}

    first = missing[0]
    if first == cp and choices:
        turn += [
            replies.message(replies.MATCHES_TEXT, replies.matches_card(choices)),
            replies.suggestions([c["name"] for c in choices][:4]),
        ]
        phase = "awaiting_choice"
    else:
        question = replies.QUESTIONS[first]
        if note is not None and first == "amount":
            question = f"{note} {question}"
        turn.append(replies.message(question))
        if first == "amount":
            chips = replies.amount_chips(action)
        elif first == "agent":
            chips = await sl.agent_names(mfs)
        else:
            chips = []
        turn.append(replies.suggestions([*chips, replies.CANCEL_CHIP][:4]))
        phase = "collecting"
    turn.append(progress_part(action, slots, False))
    return {**update, "phase": phase, "turn": turn}


def slot_ready(action: str, slots: dict[str, Any]) -> bool:
    """Every slot except the amount is valid."""
    return all(sl.slot_filled(slots, s) for s in sl.SLOT_ORDER[action] if s != "amount")


# apply_yes_no


async def apply_yes_no(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """awaiting_switch: yes drops the current action (cancelled, switched) and starts the held
    one; no repeats the pending question. awaiting_confirmation (model answer_yes_no): no
    cancels; yes is not consent to pay: the consent re-prompt, then await_confirmation."""
    intent, rest = _head(state, "answer_yes_no")
    if intent is not None:
        answer = intent["arguments"].get("answer")
    else:
        word = normalized(state["user_text"])
        answer = "yes" if word in YES_WORDS else "no" if word in NO_WORDS else None
    phase, action, held = state["phase"], state["action"], state["held_action"]

    if phase == "awaiting_switch":
        if answer == "yes" and held is not None and action is not None:
            turn = [
                *state["turn"],
                replies.message(
                    replies.cancelled_text(action, "switched"),
                    replies.cancelled_card(action, "switched"),
                ),
            ]
            return {**IDLE_ACTION, "held_action": held, "intents": rest, "turn": turn}
        restore = held.get("phase", "collecting") if held else "collecting"
        turn = list(state["turn"])
        if action is not None:
            turn.append(replies.message(replies.keep_going_text(action)))
        return {"intents": rest, "held_action": None, "phase": restore, "turn": turn}

    if phase == "awaiting_confirmation" and answer == "no":
        return {"intents": [CANCEL_INTENT, *rest]}
    if phase == "awaiting_confirmation" and answer == "yes" and action is not None:
        # Not consent to pay (H-001): re-prompt for the Confirm chip or word, no new summary.
        # Routing: await_confirmation (never prepare_pin). The run stops at that interrupt and
        # `reply` is not reached: save the reply text now.
        turn = [
            *state["turn"],
            replies.message(replies.CONSENT_TEXT),
            replies.suggestions(list(replies.CONFIRM_CHIPS)),
            progress_part(action, state["slots"], False),
        ]
        history = with_history(state["history"], "assistant", replies.turn_text(turn))
        return {"intents": [], "turn": turn, "history": history}
    return {"intents": rest}


# cancel


async def cancel(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """cancel_action and every cancelled reason. A customer cancel also clears the queue."""
    intent, rest = _head(state, "cancel_action")
    if intent is not None:
        reason = "user"
    elif state["invalid_streak"] >= INVALID_STREAK_LIMIT:
        reason = "invalid_details"
    elif _execution_failed(state["turn"]):
        reason = "failed"
    elif state["phase"] == "awaiting_pin" and state["tries_left"] <= 0:
        reason = "pin_tries"
    else:
        reason = "user"
    action = state["action"]
    turn = list(state["turn"])
    if action is not None:
        turn.append(
            replies.message(
                replies.cancelled_text(action, reason), replies.cancelled_card(action, reason)
            )
        )
    else:
        turn.append(replies.message(replies.CANCELLED_USER_TEXT))
    turn.append(replies.progress(None, {}, False))
    update: dict[str, Any] = {**IDLE_ACTION, "intents": rest, "turn": turn}
    if reason == "user":
        update["queue"] = []
    return update


def _execution_failed(turn: list[dict[str, Any]]) -> bool:
    """finish just added a processing card with a failed step (MFS refused the payment)."""
    messages = [p for p in turn if p.get("kind") == "message"]
    card = messages[-1].get("card") if messages else None
    return bool(
        card
        and card.get("type") == "processing"
        and any(s.get("status") == "failed" for s in card.get("steps", []))
    )


# decide_confirm


async def decide_confirm(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """All slots valid. Auto-approve (R-10) skips the confirmation only when all hold: the
    setting is on for this action (read by start_or_switch), `phrasing` is "command", and
    `one_shot` (every slot came in the starting message, valid first try, one match).
    The summary is written here because a node that interrupts cannot write state first."""
    action = state["action"]
    slots = state["slots"]
    quote = state["quote"]
    if action is None or quote is None:
        return {"auto_approve": False}
    auto = bool(state["auto_approve"]) and state["one_shot"] and state["phrasing"] == "command"
    amount_poisha = slots["amount_taka"] * 100
    if auto:
        card = replies.summary_card(action, slots, amount_poisha, quote, confirm_skipped=True)
        turn = [*state["turn"], replies.message(replies.auto_approve_text(action), card)]
        # prepare_pin adds the pin_request card and saves the reply text in history.
        return {"auto_approve": True, "turn": turn}
    card = replies.summary_card(action, slots, amount_poisha, quote)
    turn = [
        *state["turn"],
        replies.message(replies.CONFIRM_TEXT, card),
        replies.suggestions(list(replies.CONFIRM_CHIPS)),
        progress_part(action, slots, False),
    ]
    return {
        "phase": "awaiting_confirmation",
        "auto_approve": False,
        "turn": turn,
        # The run stops at the interrupt and `reply` is not reached: save the reply text now.
        "history": with_history(state["history"], "assistant", replies.turn_text(turn)),
    }


# next_queued


async def next_queued(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """The next chained action starts once none is active (routing: start_or_switch)."""
    queue = state["queue"]
    if not queue or state["action"] is not None:
        return {}
    return {"intents": [queue[0], *state["intents"]], "queue": queue[1:]}
