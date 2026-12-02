"""Vendor-neutral LLM types (contracts/ai.md, Provider abstraction). No SDK import here."""

from dataclasses import dataclass
from typing import Any, Literal

ToolChoice = Literal["auto", "required", "none"]
FinishReason = Literal["stop", "tool_calls", "length", "other"]
Role = Literal["user", "assistant", "tool"]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema object


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    content: str  # JSON text {ok,status,error}


@dataclass(frozen=True)
class Message:
    """A `tool` message carries every result of one round."""

    role: Role
    text: str | None = None
    tool_calls: tuple[ToolCall, ...] = ()
    tool_results: tuple[ToolResult, ...] = ()


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class LLMResponse:
    text: str | None
    tool_calls: list[ToolCall]
    finish_reason: FinishReason
    usage: Usage | None
