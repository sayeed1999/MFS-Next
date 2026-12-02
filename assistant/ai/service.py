"""ChatEngine: the entrypoint the chat endpoints call (contracts/ai.md)."""

import logging
import uuid
from typing import Any

from mcp_client import MfsClient, MfsError, MfsUnavailable

from ai.errors import ChatError
from ai.llm import LLMClient
from ai.loop import run_turn
from ai.replies import ReplyBuilder
from ai.store import Conversation, ConversationStore
from config import AISettings


def _unavailable() -> ChatError:
    return ChatError(503, "MFS_UNAVAILABLE", "The MFS service is not answering.")


def _not_found() -> ChatError:
    return ChatError(404, "CONVERSATION_NOT_FOUND", "Conversation not found.")


class ChatEngine:
    def __init__(
        self, settings: AISettings, mfs: MfsClient, model: LLMClient, logger: logging.Logger
    ) -> None:
        self._settings = settings
        self._mfs = mfs
        self._model = model
        self._log = logger
        self._store = ConversationStore()

    async def start_conversation(self, customer_id: str) -> dict[str, Any]:
        try:
            customer = await self._mfs.get_customer(customer_id)
        except MfsError as exc:
            if exc.code == "CUSTOMER_NOT_FOUND":
                raise ChatError(404, "CUSTOMER_NOT_FOUND", "No customer with that id.") from None
            raise ChatError(502, "AI_PROVIDER_ERROR", "Unexpected MFS error.") from None
        except MfsUnavailable:
            raise _unavailable() from None
        conv = Conversation(id=uuid.uuid4().hex, customer_id=customer_id)
        self._store.save(conv)
        return ReplyBuilder().build(conv, customer.balance_poisha)

    async def handle_message(self, conversation_id: str, text: str) -> dict[str, Any]:
        stored = self._store.get(conversation_id)
        if stored is None:
            raise _not_found()
        work = stored.snapshot()  # the stored state changes only when the turn succeeds
        try:
            ctx = await run_turn(work, text, self._mfs, self._model, self._log)
            balance = ctx.balance_poisha
            if balance is None:
                balance = (await self._mfs.get_customer(work.customer_id)).balance_poisha
        except MfsUnavailable:
            raise _unavailable() from None
        except MfsError as exc:
            if exc.code == "CUSTOMER_NOT_FOUND":
                raise ChatError(404, "CUSTOMER_NOT_FOUND", "No customer with that id.") from None
            raise ChatError(502, "AI_PROVIDER_ERROR", "Unexpected MFS error.") from None
        work.remember(text, ctx.reply.text())
        self._store.save(work)
        return ctx.reply.build(work, balance)

    async def submit_pin(self, conversation_id: str, pin: str) -> dict[str, Any]:
        conv = self._store.get(conversation_id)
        if conv is None:
            raise _not_found()
        raise ChatError(409, "NO_PENDING_PIN", "There is no payment waiting for a PIN.")

    def reset_all(self) -> None:
        self._store.reset_all()
