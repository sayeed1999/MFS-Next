"""Tool handlers. T-04: show_help, ask_clarification, show_balance, show_transactions.
The action tools return NOT_IMPLEMENTED until T-09 (removed there)."""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from mcp_client import MfsClient, MfsError
from pydantic import BaseModel

from ai import replies
from ai.errors import ChatError
from ai.replies import ReplyBuilder
from ai.store import Conversation

TX_CAP = 10


@dataclass
class TurnContext:
    conv: Conversation
    mfs: MfsClient
    log: logging.Logger
    reply: ReplyBuilder
    ended: bool = False
    balance_poisha: int | None = None


Handler = Callable[[TurnContext, Any], Awaitable[dict[str, Any]]]


def _ok(status: str) -> dict[str, Any]:
    return {"ok": True, "status": status, "error": None}


def _fail(error: str) -> dict[str, Any]:
    return {"ok": False, "status": "failed", "error": error}


def _mfs_failure(exc: MfsError) -> dict[str, Any]:
    if exc.code == "CUSTOMER_NOT_FOUND":
        raise ChatError(404, "CUSTOMER_NOT_FOUND", "No customer with that id.")
    return _fail(exc.code)


async def show_help(ctx: TurnContext, args: Any) -> dict[str, Any]:
    text = {
        "greeting": replies.GREETING_TEXT,
        "capabilities": replies.CAPABILITIES_TEXT,
        "out_of_scope": replies.OUT_OF_SCOPE_TEXT,
    }[args.reason]
    ctx.reply.add(text, replies.help_card())
    ctx.ended = True
    return _ok("shown")


async def ask_clarification(ctx: TurnContext, args: Any) -> dict[str, Any]:
    if args.reason == "ambiguous_action" and args.candidate_actions:
        cands = list(dict.fromkeys(args.candidate_actions))
        ctx.reply.add(replies.clarification_text(cands))
        ctx.reply.suggestions = [replies.ACTION_PHRASES[c][1] for c in cands]
    else:
        ctx.reply.add(replies.UNCLEAR_TEXT, replies.help_card())
    ctx.ended = True
    return _ok("asked")


async def show_balance(ctx: TurnContext, args: Any) -> dict[str, Any]:
    try:
        customer = await ctx.mfs.get_customer(ctx.conv.customer_id)
    except MfsError as exc:
        return _mfs_failure(exc)
    ctx.balance_poisha = customer.balance_poisha
    ctx.reply.add(
        f"Your balance is {replies.taka(customer.balance_poisha)}.",
        replies.balance_card(customer.balance_poisha),
    )
    ctx.ended = True
    return _ok("shown")


async def show_transactions(ctx: TurnContext, args: Any) -> dict[str, Any]:
    requested = args.limit
    capped = requested > TX_CAP
    try:
        result = await ctx.mfs.get_transactions(ctx.conv.customer_id, min(requested, TX_CAP))
    except MfsError as exc:
        return _mfs_failure(exc)
    ctx.ended = True
    if not result.items:
        ctx.reply.add(replies.NO_TRANSACTIONS_TEXT)
        return _ok("empty")
    items = [item.model_dump() for item in result.items]
    text = replies.CAP_TEXT if capped else f"Here are your last {len(items)} transactions."
    ctx.reply.add(text, replies.transactions_card(items, requested, capped))
    return _ok("shown")


async def not_implemented(ctx: TurnContext, args: BaseModel) -> dict[str, Any]:
    return _fail("NOT_IMPLEMENTED")


HANDLERS: dict[str, Handler] = {
    "show_help": show_help,
    "ask_clarification": ask_clarification,
    "show_balance": show_balance,
    "show_transactions": show_transactions,
    "start_action": not_implemented,
    "update_details": not_implemented,
    "answer_yes_no": not_implemented,
    "cancel_action": not_implemented,
}
