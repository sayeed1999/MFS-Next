"""The per-message tool loop (contracts/ai.md, Engine per message, steps 2 to 4)."""

import json
import logging

from mcp_client import MfsClient

from ai import replies
from ai.flows import HANDLERS, TurnContext, ask_clarification
from ai.guardrails import MAX_CALLS, MAX_ROUNDS, Accepted, check_call
from ai.llm import LLMClient, Message, ToolResult
from ai.prompts import build_system
from ai.replies import ReplyBuilder
from ai.store import Conversation
from ai.tools import AskClarification, tool_definitions


def _history(conv: Conversation, text: str) -> list[Message]:
    messages: list[Message] = []
    for turn in conv.turns:
        messages.append(Message(role="user", text=turn["user"]))
        messages.append(Message(role="assistant", text=turn["reply"] or "(no reply)"))
    messages.append(Message(role="user", text=text))
    return messages


async def run_turn(
    conv: Conversation, text: str, mfs: MfsClient, model: LLMClient, log: logging.Logger
) -> TurnContext:
    """Runs on a working copy of the conversation. ChatError from the model propagates."""
    ctx = TurnContext(conv=conv, mfs=mfs, log=log, reply=ReplyBuilder())
    if conv.state == "awaiting_pin":  # pre-router: only the PIN pad moves this state
        ctx.reply.add(replies.PIN_HINT_TEXT)
        return ctx

    messages = _history(conv, text)
    calls_made = 0
    invalid_seen = 0
    rejected = False
    rounds = 0
    names: list[str] = []

    while rounds < MAX_ROUNDS and not ctx.ended and calls_made < MAX_CALLS:
        rounds += 1
        # The loop decides from tool_calls only, never from finish_reason.
        turn = await model.chat(
            system=build_system(conv),
            messages=messages,
            tools=tool_definitions(conv.state),
            tool_choice="required" if rounds == 1 else "auto",
        )
        if not turn.tool_calls:
            break
        calls = turn.tool_calls[: MAX_CALLS - calls_made]
        if len(calls) < len(turn.tool_calls):
            log.warning("TOOL_CALL_LIMIT dropped extra calls")
        calls_made += len(calls)

        results: list[dict[str, object]] = []
        for call in calls:
            checked = check_call(call.name, call.arguments, conv.state, log)
            if isinstance(checked, Accepted):
                result = await HANDLERS[call.name](ctx, checked.args)
                names.append(f"{call.name}:{result['status']}")
            else:
                result = {"ok": False, "status": "rejected", "error": checked.error}
                if checked.error == "TOOL_NOT_ALLOWED":
                    rejected = True
                else:
                    invalid_seen += 1
                    if invalid_seen >= 2 and not ctx.ended:
                        await ask_clarification(ctx, AskClarification(reason="unclear"))
            results.append(result)

        if ctx.ended:
            break
        if rejected and not ctx.reply.messages:
            break  # a turn of only rejected calls is not given another chance
        messages.append(Message(role="assistant", tool_calls=tuple(calls)))
        messages.append(
            Message(
                role="tool",
                tool_results=tuple(
                    ToolResult(c.id, json.dumps({k: r[k] for k in ("ok", "status", "error")}))
                    for c, r in zip(calls, results, strict=True)
                ),
            )
        )

    if not ctx.reply.messages:
        if rejected:
            ctx.reply.add(replies.REJECTED_TEXT, replies.help_card())
        else:
            await ask_clarification(ctx, AskClarification(reason="unclear"))
    log.info(
        "turn",
        extra={
            "fields": {
                "conversation_id": conv.id,
                "rounds": rounds,
                "tool_calls": calls_made,
                "tools": names,
                "rejected": rejected,
            }
        },
    )
    return ctx
