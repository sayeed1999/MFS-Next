"""FakeLLMClient: scripted responses for tests. Never calls a provider."""

from collections.abc import Sequence
from typing import Any

from ai.llm.base import MAX_TOKENS, TEMPERATURE
from ai.llm.types import LLMResponse, Message, ToolChoice, ToolSpec


class FakeLLMClient:
    """Returns the scripted responses in order; an exception in the script is raised.
    When the script runs out it returns a response with no tool call.
    `requests` records each call's neutral arguments."""

    provider = "fake"
    model = "fake"

    def __init__(self, script: Sequence[LLMResponse | BaseException]) -> None:
        self._script: list[LLMResponse | BaseException] = list(script)
        self.requests: list[dict[str, Any]] = []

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
        self.requests.append(
            {
                "system": system,
                "messages": list(messages),
                "tools": list(tools),
                "tool_choice": tool_choice,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
        )
        if not self._script:
            return LLMResponse(text=None, tool_calls=[], finish_reason="stop", usage=None)
        item = self._script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item
