"""Confirmation and PIN nodes (contracts/ai.md, PIN step). T-09: await_confirmation (the
confirmation interrupt) and prepare_pin. T-10: await_pin, execute, finish.

execute is the only node with a side effect. It is reachable only from await_pin, resumed by
ChatEngine.submit_pin with {kind: "pin", ticket}. The PIN itself lives only in PinVault: the
ticket reaches execute through the run config (`configurable.pin_ticket`, set by submit_pin),
never through graph state, so no checkpoint, log, or model call ever holds the PIN."""

from typing import Any

from langgraph.config import get_config
from langgraph.types import Command, interrupt
from mcp_client import MfsError

from ai import replies
from ai.errors import ChatError
from ai.graph import slots as sl
from ai.graph.deps import GraphDeps
from ai.graph.nodes_action import IDLE_ACTION, progress_part
from ai.graph.pin_vault import PinTicketError
from ai.graph.routing import CHANGE_AMOUNT, NO_WORDS, STOP_WORDS, YES_WORDS, normalized
from ai.graph.state import PIN_TRIES, ConvState, with_history

PIN_TICKET_KEY = "pin_ticket"
OUTCOME_KIND = "execute_outcome"  # a turn part written by execute and consumed by finish


async def await_confirmation(state: ConvState, deps: GraphDeps) -> Command:
    """The summary was written by decide_confirm (or the consent re-prompt by apply_yes_no).
    Resume {kind:"text"}, normalised, whole text, no LLM: confirm words -> prepare_pin (the
    only consent to pay); no words -> cancel (reason user); "change amount" -> fill_slots
    with only the amount cleared; other text -> interpret."""
    # Side-effect free before interrupt(): a resumed node re-runs from its start.
    answer = interrupt({"kind": "confirmation", "action_id": state["action_id"]})
    text = str(answer.get("text", "")) if isinstance(answer, dict) else ""
    update = {
        "user_text": text,
        "history": with_history(state["history"], "user", text),
        "turn": [],
        "intents": [],
        "reply": None,
    }
    word = normalized(text)
    if word in YES_WORDS:
        return Command(update=update, goto="prepare_pin")
    if word in NO_WORDS:
        return Command(update=update, goto="cancel")
    if word == CHANGE_AMOUNT and state["action"] is not None:
        slots = {k: v for k, v in state["slots"].items() if k != "amount_taka"}
        update |= {
            "slots": slots,
            "quote": None,
            "one_shot": False,  # auto-approve never applies to the changed action
            "auto_approve": False,
            "phase": "collecting",
        }
        return Command(update=update, goto="fill_slots")  # asks "How much?" with the chips
    return Command(update=update, goto="interpret")


async def prepare_pin(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """Sets tries_left 3 and phase awaiting_pin, emits the pin_request card."""
    turn = [*state["turn"], replies.message(replies.PIN_REQUEST_TEXT,
                                            replies.pin_request_card(PIN_TRIES))]  # fmt: skip
    if state["action"] is not None:
        turn.append(progress_part(state["action"], state["slots"], True))
    return {
        "tries_left": PIN_TRIES,
        "phase": "awaiting_pin",
        "turn": turn,
        # The run stops at the await_pin interrupt: save the reply text now.
        "history": with_history(state["history"], "assistant", replies.turn_text(turn)),
    }


def _run_ticket() -> str | None:
    """The PinVault ticket of this run (submit_pin only), from the run config."""
    try:
        ticket = get_config().get("configurable", {}).get(PIN_TICKET_KEY)
    except RuntimeError:  # outside a graph run
        return None
    return ticket if isinstance(ticket, str) and ticket else None


def _no_pending_pin() -> ChatError:
    return ChatError(409, "NO_PENDING_PIN", "There is no payment waiting for a PIN.")


async def await_pin(state: ConvState, deps: GraphDeps) -> Command:
    """Resume {kind:"pin", ticket} (submit_pin only) -> execute. Resume {kind:"text"}:
    cancel/stop -> cancel (reason user); anything else -> the nag, then interrupt again.
    Text other than cancel/stop is never stored: it may be a PIN typed in the chat box."""
    # Side-effect free before interrupt(): a resumed node re-runs from its start.
    resume = interrupt(
        {"kind": "pin", "action_id": state["action_id"], "tries_left": state["tries_left"]}
    )
    kind = resume.get("kind") if isinstance(resume, dict) else None
    fresh: dict[str, Any] = {"turn": [], "intents": [], "reply": None}
    if kind == "pin":
        ticket = resume.get("ticket")
        if not ticket or ticket != _run_ticket() or ticket not in deps.pin_vault:
            raise _no_pending_pin()
        return Command(update=fresh, goto="execute")
    text = str(resume.get("text", "")) if isinstance(resume, dict) else ""
    if normalized(text) in STOP_WORDS:
        fresh |= {"user_text": text, "history": with_history(state["history"], "user", text)}
        return Command(update=fresh, goto="cancel")
    fresh |= {"user_text": "", "turn": [replies.message(replies.PIN_HINT_TEXT)]}
    return Command(update=fresh, goto="await_pin")


async def execute(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """Takes the PIN out of PinVault (single use) and calls MFS execute_transaction with
    idempotency_key = action_id. Registered with no retry policy. MfsUnavailable propagates
    with no state write (the engine keeps the await_pin interrupt and tries_left). The
    outcome goes to finish as one turn part; it never holds the PIN."""
    ticket = _run_ticket()
    if ticket is None:
        raise _no_pending_pin()
    try:
        try:
            pin = deps.pin_vault.take(ticket)
        except PinTicketError:
            raise _no_pending_pin() from None
        action = str(state["action"])
        slots = state["slots"]
        counterparty = slots.get("number") or str(slots.get(sl.COUNTERPARTY.get(action, ""), ""))
        try:
            result = await deps.mfs.execute_transaction(
                customer_id=state["customer_id"],  # G5: from the conversation
                action=action,  # type: ignore[arg-type]
                amount_poisha=int(slots.get("amount_taka") or 0) * 100,
                counterparty_number=str(counterparty),
                pin=pin,
                idempotency_key=str(state["action_id"]),
                auto_approved=bool(state["auto_approve"]),
            )
        except MfsError as exc:
            outcome: dict[str, Any] = {
                "kind": OUTCOME_KIND,
                "ok": False,
                "code": exc.code,
                "steps": _failed_steps(exc.details),
            }
        else:
            outcome = {
                "kind": OUTCOME_KIND,
                "ok": True,
                "code": None,
                "steps": [step.model_dump() for step in result.steps],
                "receipt": result.receipt.model_dump(),
            }
    finally:
        deps.pin_vault.discard(ticket)  # single use, also when the call fails
    deps.logger.info(
        "execute", extra={"fields": {"action": action, "outcome": outcome["code"] or "ok"}}
    )
    return {"turn": [*state["turn"], outcome]}


def _failed_steps(details: list[Any]) -> list[dict[str, Any]]:
    for item in details or []:
        if isinstance(item, dict) and isinstance(item.get("steps"), list):
            return [s for s in item["steps"] if isinstance(s, dict)]
    return [{"label": "Verifying PIN", "status": "failed"}]


async def finish(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """PIN_INCORRECT -> tries_left - 1 (0 -> cancel, pin_tries; else back to await_pin);
    another MFS error -> processing with the failed step + reason, then cancel (failed);
    success -> processing + receipt, phase idle, then next_queued."""
    outcome = next((p for p in reversed(state["turn"]) if p.get("kind") == OUTCOME_KIND), None)
    turn = [p for p in state["turn"] if p.get("kind") != OUTCOME_KIND]
    action = state["action"]
    if outcome is None:  # not reached from execute: nothing moved
        return {"turn": turn, "phase": "idle"}

    if outcome["ok"]:
        turn += [
            replies.message(replies.PROCESSING_TEXT, replies.processing_card(outcome["steps"])),
            replies.message(replies.RECEIPT_TEXT, replies.receipt_card(outcome["receipt"])),
            replies.progress(None, {}, False),
        ]
        return {**IDLE_ACTION, "turn": turn}

    if outcome["code"] == "PIN_INCORRECT":
        tries = max(state["tries_left"] - 1, 0)
        if tries == 0:  # routing: cancel (reason pin_tries)
            return {"tries_left": 0, "turn": turn}
        turn.append(replies.message(replies.PIN_WRONG_TEXT, replies.pin_request_card(tries)))
        if action is not None:
            turn.append(progress_part(action, state["slots"], True))
        return {
            "tries_left": tries,
            "turn": turn,
            # The run stops at the await_pin interrupt: save the reply text now.
            "history": with_history(state["history"], "assistant", replies.turn_text(turn)),
        }

    turn.append(
        replies.message(
            replies.execute_failed_text(str(outcome["code"])),
            replies.processing_card(outcome["steps"]),
        )
    )
    # Phase leaves awaiting_pin so routing goes to cancel; cancel reads the failed card.
    return {"phase": "idle", "turn": turn}
