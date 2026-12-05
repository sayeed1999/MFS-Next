"""The only module that reads environment variables. Loaded and validated once at import."""

import json
from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_common = SettingsConfigDict(env_file=".env", extra="ignore")


class AppSettings(BaseSettings):
    model_config = _common

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default=["http://localhost:3000", "http://localhost:3001"]
    )
    log_level: str = Field(default="info")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_origins(cls, value: Any) -> Any:
        """Accept a JSON list, or a comma list (shells and env loaders may strip the quotes)."""
        if not isinstance(value, str):
            return value
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return parsed
        except ValueError:
            pass
        return [o.strip().strip("\"'") for o in value.strip("[]").split(",") if o.strip()]


class MfsSettings(BaseSettings):
    """The MFS MCP server (mfs/ service)."""

    model_config = _common

    mfs_mcp_url: str = Field(...)
    mfs_timeout_seconds: float = Field(default=5.0)


class AISettings(BaseSettings):
    """LLM provider (contracts/ai.md, Provider abstraction). Only the selected provider's key
    is used; an empty key starts the service but every chat call answers AI_PROVIDER_ERROR.
    Provider default models live in ai/llm/factory.py."""

    model_config = _common

    llm_provider: Literal["anthropic", "openrouter", "xai", "ollama", "openai_compatible"] = Field(
        default="openrouter"
    )
    llm_model: str = Field(default="")
    anthropic_api_key: str = Field(default="", repr=False)
    openrouter_api_key: str = Field(default="", repr=False)
    openrouter_base_url: str = Field(default="https://openrouter.ai/api/v1")
    xai_api_key: str = Field(default="", repr=False)
    xai_base_url: str = Field(default="https://api.x.ai/v1")
    # Ollama on this machine: no key. In compose the base URL points at the host.
    ollama_base_url: str = Field(default="http://localhost:11434/v1")
    # Local models are slow on the first call (model load) and on CPU.
    ollama_timeout_seconds: float = Field(default=120.0)
    # Any other OpenAI-compatible endpoint (Groq, Gemini, Mistral, Cerebras, LM Studio, vLLM...).
    llm_base_url: str = Field(default="")
    llm_api_key: str = Field(default="", repr=False)
    llm_timeout_seconds: float = Field(default=20.0)
    llm_max_retries: int = Field(default=2)

    @field_validator("llm_provider", mode="before")
    @classmethod
    def _normalize_provider(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        value = value.strip().lower()
        aliases = {
            "grok": "xai",
            "openai": "openai_compatible",
            "openai-compatible": "openai_compatible",
        }
        return aliases.get(value, value)

    @model_validator(mode="after")
    def _openai_compatible_needs_endpoint(self) -> "AISettings":
        """No default endpoint or model exists for a generic provider: refuse to start."""
        if self.llm_provider == "openai_compatible":
            missing = [n for n in ("llm_base_url", "llm_model") if not getattr(self, n).strip()]
            if missing:
                names = " and ".join(n.upper() for n in missing)
                raise ValueError(f"LLM_PROVIDER=openai_compatible needs {names}")
        return self


class Settings:
    def __init__(self) -> None:
        self.app = AppSettings()
        self.mfs = MfsSettings()
        self.ai = AISettings()


@lru_cache
def get_settings() -> Settings:
    return Settings()
