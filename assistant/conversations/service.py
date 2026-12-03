"""Conversation endpoints -> ChatEngine (contracts/ai.md, Backend integration interface).
Maps ChatError to the contract error format. Never logs message text or PINs."""

from typing import Any

from ai.errors import ChatError
from ai.service import ChatEngine
from errors import ApiError


def _api_error(exc: ChatError) -> ApiError:
    return ApiError(exc.status, exc.code, exc.message)


async def start(engine: ChatEngine, customer_id: str) -> dict[str, Any]:
    try:
        return await engine.start_conversation(customer_id)
    except ChatError as exc:
        raise _api_error(exc) from None


async def send_message(engine: ChatEngine, conversation_id: str, text: str) -> dict[str, Any]:
    try:
        return await engine.handle_message(conversation_id, text)
    except ChatError as exc:
        raise _api_error(exc) from None


async def submit_pin(engine: ChatEngine, conversation_id: str, pin: str) -> dict[str, Any]:
    try:
        return await engine.submit_pin(conversation_id, pin)
    except ChatError as exc:
        raise _api_error(exc) from None
