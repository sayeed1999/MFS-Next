"""ChatEngine: the entrypoint the chat endpoints call (contracts/ai.md, Backend integration
interface). It wraps the compiled assistant_chat graph; one checkpoint thread per
conversation (thread_id = conversation_id)."""

import logging
import time
import uuid
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.types import Command
from mcp_client import MfsClient, MfsError, MfsUnavailable

from ai.errors import ChatError
from ai.graph.builder import build_graph
from ai.graph.checkpoint import delete_thread, make_checkpointer
from ai.graph.deps import GraphDeps
from ai.graph.nodes_pay import PIN_TICKET_KEY
from ai.graph.nodes_read import chat_reply
from ai.graph.pin_vault import PinVault
from ai.graph.routing import STOP_WORDS, normalized
from ai.graph.state import initial_state
from ai.llm import LLMClient
from ai.replies import build_reply
from ai.store import ConversationRegistry, Entry
from config import AISettings

RECURSION_LIMIT = 25


def _unavailable() -> ChatError:
    return ChatError(503, "MFS_UNAVAILABLE", "The MFS service is not answering.")


def _not_found() -> ChatError:
    return ChatError(404, "CONVERSATION_NOT_FOUND", "Conversation not found.")


def _mfs_error(exc: MfsError) -> ChatError:
    if exc.code == "CUSTOMER_NOT_FOUND":
        return ChatError(404, "CUSTOMER_NOT_FOUND", "No customer with that id.")
    return ChatError(502, "AI_PROVIDER_ERROR", "Unexpected MFS error.")


class ChatEngine:
    def __init__(
        self,
        settings: AISettings,
        mfs: MfsClient,
        model: LLMClient,
        logger: logging.Logger,
        *,
        checkpointer: BaseCheckpointSaver | None = None,
    ) -> None:
        self._mfs = mfs
        self._model = model
        self._log = logger
        self._saver = checkpointer if checkpointer is not None else make_checkpointer(settings)
        self._vault = PinVault()
        self._deps = GraphDeps(
            settings=settings, mfs=mfs, model=model, pin_vault=self._vault, logger=logger
        )
        self._graph = build_graph(self._deps, self._saver)
        self._registry = ConversationRegistry(on_evict=self._drop_thread)

    @staticmethod
    def _config(conversation_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": conversation_id}, "recursion_limit": RECURSION_LIMIT}

    def _drop_thread(self, conversation_id: str) -> None:
        delete_thread(self._saver, conversation_id)

    def _entry(self, conversation_id: str) -> Entry:
        entry = self._registry.get(conversation_id)
        if entry is None:
            raise _not_found()
        return entry

    async def start_conversation(self, customer_id: str) -> dict[str, Any]:
        try:
            customer = await self._mfs.get_customer(customer_id)
        except MfsError as exc:
            raise _mfs_error(exc) from None
        except MfsUnavailable:
            raise _unavailable() from None
        conversation_id = uuid.uuid4().hex
        # Seed the thread as a finished run (as_node="reply" -> END): nothing is pending.
        await self._graph.aupdate_state(
            self._config(conversation_id),
            initial_state(conversation_id, customer_id, customer.number),
            as_node="reply",
        )
        self._registry.add(conversation_id, customer_id)
        return build_reply(conversation_id, "idle", customer.balance_poisha, [])

    async def handle_message(self, conversation_id: str, text: str) -> dict[str, Any]:
        entry = self._entry(conversation_id)
        async with entry.lock:
            config = self._config(conversation_id)
            before = await self._graph.aget_state(config)
            if before.next:  # a pending interrupt: resume it at the same point
                if "await_pin" in before.next and normalized(text) not in STOP_WORDS:
                    # Only cancel/stop matter at the PIN step; anything else gets the nag.
                    # Never put it in the resume write: it may be a PIN typed in the chat box.
                    text = ""
                payload: Any = Command(resume={"kind": "text", "text": text})
                kind = "resume"
            else:
                payload = {"user_text": text}
                kind = "message"
            return await self._run(conversation_id, payload, before, kind)

    async def submit_pin(self, conversation_id: str, pin: str) -> dict[str, Any]:
        entry = self._entry(conversation_id)
        async with entry.lock:
            config = self._config(conversation_id)
            before = await self._graph.aget_state(config)
            if "await_pin" not in before.next:
                raise ChatError(409, "NO_PENDING_PIN", "There is no payment waiting for a PIN.")
            # No LLM on this path. The PIN stays in PinVault; only the random ticket travels:
            # in the resume value and in this run's config, where `execute` takes it from.
            # Every try resumes the same pending action, so execute sends the same
            # idempotency_key (action_id) each time.
            ticket = self._vault.put(pin)
            try:
                payload = Command(resume={"kind": "pin", "ticket": ticket})
                return await self._run(
                    conversation_id, payload, before, "pin", extra={PIN_TICKET_KEY: ticket}
                )
            finally:
                self._vault.discard(ticket)  # single use, also on failure

    def reset_all(self) -> None:
        self._registry.reset_all()  # deletes every checkpoint thread (on_evict)
        self._vault.clear()

    async def _run(
        self,
        conversation_id: str,
        payload: Any,
        before: Any,
        kind: str,
        *,
        extra: dict[str, Any] | None = None,
    ) -> dict:
        config = self._config(conversation_id)
        run_config = {**config, "configurable": {**config["configurable"], **(extra or {})}}
        started = time.perf_counter()
        outcome = "error"
        try:
            values = await self._graph.ainvoke(payload, run_config)
            if values.get("__interrupt__"):
                # The run stopped at an interrupt; reply was not reached.
                outcome = "interrupt"
                snapshot = await self._graph.aget_state(config)
                return await chat_reply(snapshot.values, self._deps)
            outcome = "reply"
            return values["reply"]
        except BaseException as exc:
            await self._rollback(before)
            if isinstance(exc, MfsUnavailable):
                raise _unavailable() from None
            if isinstance(exc, MfsError):
                raise _mfs_error(exc) from None
            raise
        finally:
            fields = {
                "conversation_id": conversation_id,
                "run": kind,
                "outcome": outcome,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            }
            self._log.info("chat_run", extra={"fields": fields})

    async def _rollback(self, before: Any) -> None:
        """A failed run leaves the conversation as it was before the message: the pre-run
        checkpoint becomes the latest again (earlier checkpoints stay in the thread)."""
        try:
            await self._graph.aupdate_state(before.config, None, as_node="__copy__")
        except Exception as exc:  # noqa: BLE001 - keep the original error
            self._log.error("rollback_failed", extra={"fields": {"exc_type": type(exc).__name__}})
