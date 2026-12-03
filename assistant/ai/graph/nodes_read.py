"""Read nodes: read_only (show_balance, show_transactions), help, clarify, reply.
Behaviour of the T-04 handlers, unchanged. All text comes from ai/replies.py."""

from typing import Any

from mcp_client import MfsError

from ai import replies
from ai.errors import ChatError
from ai.graph.deps import GraphDeps
from ai.graph.state import ConvState, with_history
from ai.tools import AskClarification, ShowHelp, ShowTransactions

TX_CAP = 10


def _customer_not_found(exc: MfsError) -> None:
    if exc.code == "CUSTOMER_NOT_FOUND":
        raise ChatError(404, "CUSTOMER_NOT_FOUND", "No customer with that id.") from None


def _pop(state: ConvState, name: str | tuple[str, ...]) -> tuple[dict[str, Any] | None, list]:
    """The head intent when it belongs to this node, and the intents left after it."""
    names = (name,) if isinstance(name, str) else name
    intents = state["intents"]
    if intents and intents[0]["name"] in names:
        return intents[0], intents[1:]
    return None, intents


async def read_only(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    intent, rest = _pop(state, ("show_balance", "show_transactions"))
    if intent is None:
        return {}
    customer_id = state["customer_id"]  # G5: from the conversation, never from the model
    parts: list[dict[str, Any]] = []
    try:
        if intent["name"] == "show_balance":
            customer = await deps.mfs.get_customer(customer_id)
            parts.append(
                replies.message(
                    f"Your balance is {replies.taka(customer.balance_poisha)}.",
                    replies.balance_card(customer.balance_poisha),
                )
            )
        else:
            requested = ShowTransactions.model_validate(intent["arguments"]).limit
            capped = requested > TX_CAP
            result = await deps.mfs.get_transactions(customer_id, min(requested, TX_CAP))
            if not result.items:
                parts.append(replies.message(replies.NO_TRANSACTIONS_TEXT))
            else:
                items = [item.model_dump() for item in result.items]
                text = (
                    replies.CAP_TEXT if capped else f"Here are your last {len(items)} transactions."
                )
                parts.append(
                    replies.message(text, replies.transactions_card(items, requested, capped))
                )
    except MfsError as exc:
        _customer_not_found(exc)
        raise
    return {"intents": rest, "turn": [*state["turn"], *parts]}


async def help_node(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    intent, rest = _pop(state, "show_help")
    reason = ShowHelp.model_validate(intent["arguments"]).reason if intent else "capabilities"
    text = {
        "greeting": replies.GREETING_TEXT,
        "capabilities": replies.CAPABILITIES_TEXT,
        "out_of_scope": replies.OUT_OF_SCOPE_TEXT,
    }[reason]
    return {"intents": rest, "turn": [*state["turn"], replies.message(text, replies.help_card())]}


async def clarify(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """ask_clarification, or the unclear reply when dispatch found no intent."""
    intent, rest = _pop(state, "ask_clarification")
    args = (
        AskClarification.model_validate(intent["arguments"])
        if intent
        else AskClarification(reason="unclear")
    )
    turn = list(state["turn"])
    if args.reason == "ambiguous_action" and args.candidate_actions:
        cands = list(dict.fromkeys(args.candidate_actions))
        turn.append(replies.message(replies.clarification_text(cands)))
        turn.append(replies.suggestions([replies.ACTION_PHRASES[c][1] for c in cands]))
    else:
        turn.append(replies.message(replies.UNCLEAR_TEXT, replies.help_card()))
    return {"intents": rest, "turn": turn}


async def chat_reply(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """ChatReply from `turn`, with the balance from MFS get_customer."""
    try:
        customer = await deps.mfs.get_customer(state["customer_id"])
    except MfsError as exc:
        _customer_not_found(exc)
        raise
    return replies.build_reply(
        state["conversation_id"], state["phase"], customer.balance_poisha, state["turn"]
    )


async def reply(state: ConvState, deps: GraphDeps) -> dict[str, Any]:
    """Builds the ChatReply, saves the reply text in history, ends the run."""
    chat = await chat_reply(state, deps)
    return {
        "reply": chat,
        "intents": [],
        "history": with_history(state["history"], "assistant", replies.turn_text(state["turn"])),
    }
