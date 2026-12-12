"""Validated application configuration."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings with safe local defaults."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="APP_",
        extra="ignore",
        frozen=True,
    )

    name: str = "Agent Platform"
    env: Literal["development", "test", "production"] = "development"
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    database_url: str = "sqlite:///./data/agent-platform.db"
    privacy_mode: Literal["local_only", "hybrid", "cloud"] = "local_only"
    ollama_base_url: str = "http://127.0.0.1:11434"
    mcp_allowed_commands: str = ""
    mcp_allowed_http_hosts: str = ""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide immutable settings instance."""

    return Settings()
