"""Model client interface and the Anthropic implementation. The only module importing anthropic."""

import logging
from dataclasses import dataclass, field
from typing import Any, Protocol

import anthropic

from ai.errors import ChatError
from config import AISettings

TEMPERATURE = 0
MAX_TOKENS = 512


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ModelTurn:
    tool_calls: list[ToolCall] = field(default_factory=list)
    stop_reason: str = "end_turn"


class ModelClient(Protocol):
    async def create(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: dict[str, Any],
    ) -> ModelTurn: ...


def provider_timeout() -> ChatError:
    return ChatError(503, "AI_PROVIDER_TIMEOUT", "The assistant took too long to answer.")


def provider_error() -> ChatError:
    return ChatError(502, "AI_PROVIDER_ERROR", "The assistant is unavailable.")


class AnthropicModelClient:
    """Anthropic Messages API. Timeout and retries come from AISettings; the SDK retries
    connection errors, 408, 409, 429 and 5xx only."""

    def __init__(self, settings: AISettings, logger: logging.Logger) -> None:
        self._model = settings.ai_model
        self._has_key = bool(settings.anthropic_api_key.strip())
        self._log = logger
        self._client = anthropic.AsyncAnthropic(
            api_key=settings.anthropic_api_key or "missing",
            timeout=settings.ai_timeout_seconds,
            max_retries=settings.ai_max_retries,
        )

    async def create(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: dict[str, Any],
    ) -> ModelTurn:
        if not self._has_key:
            self._log.error("AI_PROVIDER_ERROR missing api key")
            raise provider_error()
        try:
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=MAX_TOKENS,
                temperature=TEMPERATURE,
                system=system,
                messages=messages,  # type: ignore[arg-type]
                tools=tools,  # type: ignore[arg-type]
                tool_choice=tool_choice,  # type: ignore[arg-type]
            )
        except anthropic.APITimeoutError:
            self._log.error("AI_PROVIDER_TIMEOUT")
            raise provider_timeout() from None
        except anthropic.APIError as exc:
            # Type only: provider messages may echo request content.
            self._log.error(
                "AI_PROVIDER_ERROR", extra={"fields": {"exc_type": type(exc).__name__}}
            )
            raise provider_error() from None
        calls = [
            ToolCall(id=block.id, name=block.name, arguments=dict(block.input or {}))
            for block in response.content
            if block.type == "tool_use"
        ]
        return ModelTurn(tool_calls=calls, stop_reason=str(response.stop_reason or ""))
