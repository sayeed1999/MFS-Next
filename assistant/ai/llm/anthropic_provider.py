"""Anthropic Messages API adapter. The only module importing `anthropic`."""

import logging
import time
from collections.abc import Sequence
from typing import Any

import anthropic

from ai.llm.base import (
    INVALID_JSON,
    MAX_TOKENS,
    TEMPERATURE,
    failed,
    log_call,
    missing_key,
    provider_error,
    provider_timeout,
)
from ai.llm.types import (
    FinishReason,
    LLMResponse,
    Message,
    ToolCall,
    ToolChoice,
    ToolSpec,
    Usage,
)
from config import AISettings

PROVIDER = "anthropic"
_CHOICE = {"auto": "auto", "required": "any", "none": "none"}
_FINISH: dict[str, FinishReason] = {
    "end_turn": "stop",
    "stop_sequence": "stop",
    "tool_use": "tool_calls",
    "max_tokens": "length",
}


def _message(m: Message) -> dict[str, Any]:
    if m.role == "user":
        return {"role": "user", "content": m.text or ""}
    if m.role == "assistant":
        if not m.tool_calls:
            return {"role": "assistant", "content": m.text or ""}
        blocks: list[dict[str, Any]] = [{"type": "text", "text": m.text}] if m.text else []
        blocks += [
            {"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments}
            for c in m.tool_calls
        ]
        return {"role": "assistant", "content": blocks}
    return {
        "role": "user",
        "content": [
            {"type": "tool_result", "tool_use_id": r.call_id, "content": r.content}
            for r in m.tool_results
        ],
    }


def to_anthropic_request(
    system: str,
    messages: Sequence[Message],
    tools: Sequence[ToolSpec],
    tool_choice: ToolChoice,
) -> dict[str, Any]:
    request: dict[str, Any] = {"system": system, "messages": [_message(m) for m in messages]}
    if tools:
        request["tools"] = [
            {"name": t.name, "description": t.description, "input_schema": t.parameters}
            for t in tools
        ]
        request["tool_choice"] = {"type": _CHOICE[tool_choice]}
    return request


def from_anthropic_response(resp: Any) -> LLMResponse:
    texts: list[str] = []
    calls: list[ToolCall] = []
    for block in resp.content or []:
        if block.type == "text":
            texts.append(block.text)
        elif block.type == "tool_use":
            args = block.input if isinstance(block.input, dict) else INVALID_JSON
            calls.append(ToolCall(id=block.id, name=block.name, arguments=dict(args)))
    usage = None
    if resp.usage is not None:
        usage = Usage(resp.usage.input_tokens or 0, resp.usage.output_tokens or 0)
    return LLMResponse(
        text="".join(texts) if texts else None,
        tool_calls=calls,
        finish_reason=_FINISH.get(str(resp.stop_reason or ""), "other"),
        usage=usage,
    )


class AnthropicClient:
    """Timeout and retries come from AISettings; the SDK retries connection errors,
    408, 409, 429 and 5xx only. `settings.llm_model` is resolved by the factory."""

    provider = PROVIDER

    def __init__(self, settings: AISettings, logger: logging.Logger) -> None:
        self.model = settings.llm_model
        self._has_key = bool(settings.anthropic_api_key.strip())
        self._log = logger
        self._client = anthropic.AsyncAnthropic(
            api_key=settings.anthropic_api_key or "missing",
            timeout=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )

    async def chat(
        self,
        *,
        system: str,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        tool_choice: ToolChoice = "auto",
        max_tokens: int = MAX_TOKENS,
        temperature: float = TEMPERATURE,
    ) -> LLMResponse:
        if not self._has_key:
            raise missing_key(self._log, PROVIDER)
        request = to_anthropic_request(system, messages, tools, tool_choice)
        started = time.perf_counter()
        try:
            resp = await self._client.messages.create(
                model=self.model, max_tokens=max_tokens, temperature=temperature, **request
            )
        except anthropic.APITimeoutError as exc:
            failed(self._log, PROVIDER, "AI_PROVIDER_TIMEOUT", exc)
            raise provider_timeout() from None
        except anthropic.APIError as exc:
            failed(self._log, PROVIDER, "AI_PROVIDER_ERROR", exc)
            raise provider_error() from None
        response = from_anthropic_response(resp)
        log_call(self._log, PROVIDER, self.model, response, started)
        return response
