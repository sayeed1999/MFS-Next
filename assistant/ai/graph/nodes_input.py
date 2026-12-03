"""Input nodes: ingest, pre_route, interpret (the bounded LLM tool loop), dispatch.
The interpret node only turns text into validated intents; it runs no handler and sends no
MFS data to the model (contracts/ai.md, Interpret node, Principles 1 to 3)."""

import json
from typing import Any

from ai import replies
from ai.graph.deps import GraphDeps
from ai.graph.state import ConvState, with_history
from ai.guardrails import MAX_CALLS, MAX_ROUNDS, Accepted, check_call
from ai.llm import Message, ToolResult
from ai.prompts import build_system
from ai.tools import tool_definitions

UNCLEAR_INTENT: dict[str, Any] = {"name": "ask_clarification", "arguments": {"reason": "unclear"}}
ACCEPTED = {"ok": True, "status": "accepted", "error": None}


def _rejected(code: str) -> dict[str, Any]:
    return {"ok": False, "status": "rejected", "error": code}


async def ingest(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    text = state["user_text"]
    return {
        "user_text": text,
        "history": with_history(state["history"], "user", text),
        "turn": [],
        "intents": [],
        "reply": None,
    }


async def pre_route(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """Deterministic, no LLM. The next hop is routing.route_pre_route."""
    if state["phase"] == "awaiting_pin":
        return {"turn": [*state["turn"], replies.message(replies.PIN_HINT_TEXT)]}
    return {}


def _messages(history: list[dict[str, str]]) -> list[Message]:
    """The last 6 turns; the newest entry is this message (added by ingest)."""
    out: list[Message] = []
    for entry in history:
        if entry["role"] == "user":
            out.append(Message(role="user", text=entry["text"]))
        else:
            out.append(Message(role="assistant", text=entry["text"] or "(no reply)"))
    return out


async def interpret(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """Bounded tool loop: at most 5 rounds and 8 calls. ChatError from the model propagates."""
    log = deps.logger
    phase = state["phase"]
    system = build_system(state)
    tools = tool_definitions(phase)
    messages = _messages(state["history"])
    intents: list[dict[str, Any]] = []
    rounds = calls_made = invalid_seen = 0
    rejected = False
    repeat_round_one = False
    names: list[str] = []

    while rounds < MAX_ROUNDS and calls_made < MAX_CALLS:
        rounds += 1
        # Decided from tool_calls only, never from finish_reason.
        response = await deps.model.chat(
            system=system,
            messages=messages,
            tools=tools,
            tool_choice="required" if rounds == 1 or repeat_round_one else "auto",
        )
        repeat_round_one = False
        if not response.tool_calls:
            if rounds == 1:
                # Round 1 got no tool call: send the same request once more (same messages,
                # tools, "required"; no added text). It counts as a round (G6). Provider
                # errors are not retried here: ChatError propagates from chat().
                repeat_round_one = True
                log.info("interpret_retry", extra={"fields": {"round": rounds + 1}})
                continue
            break
        calls = response.tool_calls[: MAX_CALLS - calls_made]
        if len(calls) < len(response.tool_calls):
            log.warning("TOOL_CALL_LIMIT dropped extra calls")
        calls_made += len(calls)

        results: list[dict[str, Any]] = []
        round_invalid = give_up = False
        for call in calls:
            checked = check_call(call.name, call.arguments, phase, log)
            if isinstance(checked, Accepted):
                intents.append(
                    {"name": call.name, "arguments": checked.args.model_dump(exclude_none=True)}
                )
                names.append(call.name)
                results.append(ACCEPTED)
                continue
            results.append(_rejected(checked.error))
            if checked.error == "TOOL_NOT_ALLOWED":
                rejected = True
            else:
                round_invalid = True
                invalid_seen += 1
                give_up = give_up or invalid_seen >= 2

        if give_up:  # G2: a second invalid call in the turn
            intents.append(UNCLEAR_INTENT)
            break
        if intents and not round_invalid:
            break
        messages.append(Message(role="assistant", tool_calls=tuple(calls)))
        messages.append(
            Message(
                role="tool",
                tool_results=tuple(
                    ToolResult(c.id, json.dumps(r)) for c, r in zip(calls, results, strict=True)
                ),
            )
        )

    update: dict[str, Any] = {"intents": intents}
    if not intents:
        if rejected:  # G1: the turn ended with only rejected calls
            update["turn"] = [
                *state["turn"],
                replies.message(replies.REJECTED_TEXT, replies.help_card()),
            ]
        else:  # Principle 2: no tool call -> ask_clarification(unclear)
            update["intents"] = [UNCLEAR_INTENT]
    log.info(
        "interpret",
        extra={
            "fields": {
                "conversation_id": state["conversation_id"],
                "phase": phase,
                "rounds": rounds,
                "tool_calls": calls_made,
                "tools": names,
                "rejected": rejected,
            }
        },
    )
    return update


ACTION_INTENTS = ("start_action", "update_details", "answer_yes_no", "cancel_action")
TASK_INTENTS = ("start_action", "show_balance", "show_transactions")


def _task_label(intent: dict[str, Any]) -> str:
    if intent["name"] == "start_action":
        return replies.ACTION_LABELS[intent["arguments"]["action"]]
    return replies.PLAN_LABELS[intent["name"]]


async def dispatch(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """Routes by the first intent (routing.route_dispatch); the handler node pops it.
    Several actions in one message (Flow rules): instant answers run first, then the first
    start_action; later start_action calls are queued in call order and start when the
    current action ends. The plan message is added once."""
    intents = state["intents"]
    starts = [i for i in intents if i["name"] == "start_action"]
    if not starts:
        return {}
    tasks = [i for i in intents if i["name"] in TASK_INTENTS]
    others = [i for i in intents if i["name"] not in ACTION_INTENTS]
    extra = {id(i) for i in starts[1:]}
    actions = [i for i in intents if i["name"] in ACTION_INTENTS and id(i) not in extra]
    ordered = [*others, *actions]
    update: dict[str, Any] = {}
    if ordered != intents:
        update["intents"] = ordered
    if len(starts) > 1:
        update["queue"] = [*state["queue"], *starts[1:]]
    planned = any(
        p["kind"] == "message" and p["text"].startswith(replies.PLAN_PREFIX) for p in state["turn"]
    )
    if len(tasks) > 1 and not planned:
        order = [*others, *actions, *starts[1:]]
        labels = [_task_label(i) for i in order if i["name"] in TASK_INTENTS]
        update["turn"] = [*state["turn"], replies.message(replies.plan_text(labels))]
    return update
