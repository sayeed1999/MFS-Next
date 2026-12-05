"""LLMClient interface, the contract errors, and the one log line per call."""

import logging
import time
from collections.abc import Sequence
from typing import Protocol

from ai.errors import ChatError
from ai.llm.types import LLMResponse, Message, ToolChoice, ToolSpec

MAX_TOKENS = 512
TEMPERATURE = 0.0
INVALID_JSON = {"_invalid_json": True}  # Guardrail G2 rejects it (extra fields forbidden)


class LLMClient(Protocol):
    provider: str
    model: str

    async def chat(
        self,
        *,
        system: str,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        tool_choice: ToolChoice = "auto",
        max_tokens: int = MAX_TOKENS,
        temperature: float = TEMPERATURE,
    ) -> LLMResponse: ...


def provider_timeout() -> ChatError:
    return ChatError(503, "AI_PROVIDER_TIMEOUT", "The assistant took too long to answer.")


def provider_error() -> ChatError:
    return ChatError(502, "AI_PROVIDER_ERROR", "The assistant is unavailable.")


def missing_key(log: logging.Logger, provider: str) -> ChatError:
    log.error("AI_PROVIDER_ERROR missing api key", extra={"fields": {"provider": provider}})
    return provider_error()


def failed(log: logging.Logger, provider: str, code: str, exc: BaseException | None) -> None:
    """Exception type and HTTP status only: provider messages may echo request content.
    The status tells a bad key (401, or 400 on xAI) from a missing model (404) or a rate limit (429)."""
    fields: dict[str, object] = {"provider": provider}
    if exc is not None:
        fields["exc_type"] = type(exc).__name__
        status = getattr(exc, "status_code", None)
        if status is not None:
            fields["status_code"] = status
    log.error(code, extra={"fields": fields})


def log_call(
    log: logging.Logger, provider: str, model: str, response: LLMResponse, started: float
) -> None:
    usage = response.usage
    log.info(
        "llm_call",
        extra={
            "fields": {
                "provider": provider,
                "model": model,
                "finish_reason": response.finish_reason,
                "input_tokens": usage.input_tokens if usage else None,
                "output_tokens": usage.output_tokens if usage else None,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            }
        },
    )
