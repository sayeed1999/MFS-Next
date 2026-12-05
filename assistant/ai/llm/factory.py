"""get_ai_client: picks the provider adapter from LLM_PROVIDER (contracts/ai.md)."""

import logging

from ai.llm.anthropic_provider import AnthropicClient
from ai.llm.base import LLMClient
from ai.llm.openrouter_provider import (
    OllamaClient,
    OpenAICompatibleClient,
    OpenRouterClient,
    XAIClient,
    _OpenAICompatClient,
)
from config import AISettings

PROVIDERS: dict[str, type[AnthropicClient] | type[_OpenAICompatClient]] = {
    "anthropic": AnthropicClient,
    "openrouter": OpenRouterClient,
    "xai": XAIClient,
    "ollama": OllamaClient,
    "openai_compatible": OpenAICompatibleClient,
}
DEFAULT_MODELS: dict[str, str] = {
    "anthropic": "claude-haiku-4-5",
    # OpenRouter Free Models Router: picks an available free, tool-capable model per request
    # (user decision 2026-12-03).
    "openrouter": "openrouter/free",
    # xAI Grok: lowest-priced current text model (docs.x.ai, 2026-12-05).
    "xai": "grok-4.3",
    # Ollama: reliable tool calling at 7B, runs on a 16 GB laptop. `ollama pull qwen2.5:7b`.
    "ollama": "qwen2.5:7b",
    # openai_compatible has no default: AISettings requires LLM_MODEL.
    "openai_compatible": "",
}


def resolve_model(settings: AISettings) -> str:
    return settings.llm_model.strip() or DEFAULT_MODELS[settings.llm_provider]


def get_ai_client(settings: AISettings, logger: logging.Logger) -> LLMClient:
    """Called once in main.py. The provider is already validated by AISettings."""
    adapter = PROVIDERS[settings.llm_provider]
    resolved = settings.model_copy(update={"llm_model": resolve_model(settings)})
    return adapter(resolved, logger)
