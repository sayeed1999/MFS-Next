"""The only module that reads environment variables. Loaded and validated once at import."""

import json
from functools import lru_cache
from typing import Annotated, Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_common = SettingsConfigDict(env_file=".env", extra="ignore")


class AppSettings(BaseSettings):
    model_config = _common

    cors_origins: Annotated[list[str], NoDecode] = Field(default=["http://localhost:3000"])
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
    model_config = _common

    anthropic_api_key: str = Field(..., repr=False)
    ai_model: str = Field(default="claude-haiku-4-5")
    ai_timeout_seconds: float = Field(default=20.0)
    ai_max_retries: int = Field(default=2)


class Settings:
    def __init__(self) -> None:
        self.app = AppSettings()
        self.mfs = MfsSettings()
        self.ai = AISettings()


@lru_cache
def get_settings() -> Settings:
    return Settings()
