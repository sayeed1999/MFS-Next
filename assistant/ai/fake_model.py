"""FakeModelClient: scripted model turns for tests. Never calls a provider."""

from typing import Any

from ai.llm import ModelTurn


class FakeModelClient:
    """Returns the scripted turns in order; an exception in the script is raised.
    When the script runs out it returns a turn with no tool call. `requests` records each call."""

    def __init__(self, script: list[ModelTurn] | list[ModelTurn | BaseException]) -> None:
        self._script: list[ModelTurn | BaseException] = list(script)
        self.requests: list[dict[str, Any]] = []

    async def create(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: dict[str, Any],
    ) -> ModelTurn:
        self.requests.append(
            {"system": system, "messages": messages, "tools": tools, "tool_choice": tool_choice}
        )
        if not self._script:
            return ModelTurn(tool_calls=[], stop_reason="end_turn")
        item = self._script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item
