"""Vendor-neutral LLM layer (contracts/ai.md, Provider abstraction)."""

from ai.llm.base import LLMClient, provider_error, provider_timeout
from ai.llm.factory import get_ai_client
from ai.llm.types import (
    FinishReason,
    LLMResponse,
    Message,
    ToolCall,
    ToolChoice,
    ToolResult,
    ToolSpec,
    Usage,
)

__all__ = [
    "FinishReason",
    "LLMClient",
    "LLMResponse",
    "Message",
    "ToolCall",
    "ToolChoice",
    "ToolResult",
    "ToolSpec",
    "Usage",
    "get_ai_client",
    "provider_error",
    "provider_timeout",
]
