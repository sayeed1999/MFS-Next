"""The only module that reads environment variables. Loaded and validated once at import."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_common = SettingsConfigDict(env_file=".env", extra="ignore")


class AppSettings(BaseSettings):
    model_config = _common

    cors_origins: list[str] = Field(default=["http://localhost:3000"])
    log_level: str = Field(default="info")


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
