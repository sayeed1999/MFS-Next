"""OpenAI-compatible Chat Completions adapters: OpenRouter and xAI (Grok).
The only module importing `openai`."""

import json
import logging
import time
from collections.abc import Sequence
from typing import Any

import openai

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

_FINISH: dict[str, FinishReason] = {
    "stop": "stop",
    "tool_calls": "tool_calls",
    "function_call": "tool_calls",
    "length": "length",
}


def _messages(system: str, messages: Sequence[Message]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for m in messages:
        if m.role == "user":
            out.append({"role": "user", "content": m.text or ""})
        elif m.role == "assistant":
            item: dict[str, Any] = {"role": "assistant", "content": m.text or None}
            if m.tool_calls:
                item["tool_calls"] = [
                    {
                        "id": c.id,
                        "type": "function",
                        "function": {"name": c.name, "arguments": json.dumps(c.arguments)},
                    }
                    for c in m.tool_calls
                ]
            out.append(item)
        else:
            out.extend(
                {"role": "tool", "tool_call_id": r.call_id, "content": r.content}
                for r in m.tool_results
            )
    return out


def to_openai_request(
    system: str,
    messages: Sequence[Message],
    tools: Sequence[ToolSpec],
    tool_choice: ToolChoice,
) -> dict[str, Any]:
    request: dict[str, Any] = {"messages": _messages(system, messages)}
    if tools:
        request["tools"] = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                },
            }
            for t in tools
        ]
        request["tool_choice"] = tool_choice
    return request


def _arguments(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    try:
        parsed = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return dict(INVALID_JSON)
    return parsed if isinstance(parsed, dict) else dict(INVALID_JSON)


def from_openai_response(resp: Any) -> LLMResponse:
    """Raises ChatError 502 when `choices` is empty (error body with HTTP 200)."""
    choices = getattr(resp, "choices", None)
    if not choices:
        raise provider_error()
    choice = choices[0]
    message = choice.message
    calls: list[ToolCall] = []
    for i, tc in enumerate(getattr(message, "tool_calls", None) or []):
        fn = getattr(tc, "function", None)
        name = getattr(fn, "name", None) or getattr(tc, "type", None) or ""
        args = _arguments(getattr(fn, "arguments", None)) if fn is not None else dict(INVALID_JSON)
        calls.append(ToolCall(id=getattr(tc, "id", None) or f"call_{i}", name=name, arguments=args))
    usage = None
    raw_usage = getattr(resp, "usage", None)
    if raw_usage is not None:
        usage = Usage(raw_usage.prompt_tokens or 0, raw_usage.completion_tokens or 0)
    return LLMResponse(
        text=getattr(message, "content", None) or None,
        tool_calls=calls,
        finish_reason=_FINISH.get(str(getattr(choice, "finish_reason", None) or ""), "other"),
        usage=usage,
    )


class _OpenAICompatClient:
    """Shared adapter for OpenAI-compatible providers. Timeout and retries come from
    AISettings. No identifying headers are sent. `settings.llm_model` is resolved by the factory."""

    provider: str

    def __init__(self, settings: AISettings, logger: logging.Logger) -> None:
        api_key, base_url = self._endpoint(settings)
        self.model = settings.llm_model
        self._has_key = bool(api_key.strip())
        self._log = logger
        self._client = openai.AsyncOpenAI(
            base_url=base_url,
            api_key=api_key or "missing",
            timeout=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )

    @staticmethod
    def _endpoint(settings: AISettings) -> tuple[str, str]:
        raise NotImplementedError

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
        provider = self.provider
        if not self._has_key:
            raise missing_key(self._log, provider)
        request = to_openai_request(system, messages, tools, tool_choice)
        started = time.perf_counter()
        try:
            resp = await self._client.chat.completions.create(
                model=self.model, max_tokens=max_tokens, temperature=temperature, **request
            )
        except openai.APITimeoutError as exc:
            failed(self._log, provider, "AI_PROVIDER_TIMEOUT", exc)
            raise provider_timeout() from None
        except openai.APIError as exc:
            failed(self._log, provider, "AI_PROVIDER_ERROR", exc)
            raise provider_error() from None
        if not getattr(resp, "choices", None):
            failed(self._log, provider, "AI_PROVIDER_ERROR empty choices", None)
        response = from_openai_response(resp)
        log_call(self._log, provider, self.model, response, started)
        return response


class OpenRouterClient(_OpenAICompatClient):
    provider = "openrouter"

    @staticmethod
    def _endpoint(settings: AISettings) -> tuple[str, str]:
        return settings.openrouter_api_key, settings.openrouter_base_url


class XAIClient(_OpenAICompatClient):
    """xAI Grok via its OpenAI-compatible endpoint."""

    provider = "xai"

    @staticmethod
    def _endpoint(settings: AISettings) -> tuple[str, str]:
        return settings.xai_api_key, settings.xai_base_url
