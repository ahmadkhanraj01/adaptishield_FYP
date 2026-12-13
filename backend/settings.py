"""Backend configuration, read from the environment and the project ``.env``.

Values are read once and cached. ``JWT_SECRET`` has no default, so the service
refuses to start until it is set (Phase 2 design, section 7.1).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings. Environment variable names are the upper-case fields."""

    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    database_url: str = (
        "postgresql+psycopg2://adaptishield:change-me@127.0.0.1:5432/adaptishield"
    )
    jwt_secret: str = Field(min_length=1)
    jwt_expire_minutes: int = Field(default=60, ge=1)

    # Comma-separated in .env, for example "http://127.0.0.1:5173".
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=list)

    queue_max: int = Field(default=20, ge=1)
    max_tool_response: int = Field(default=100_000, ge=1)
    max_user_input: int = Field(default=10_000, ge=1)

    ollama_host: str = "http://127.0.0.1:11434"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [
                origin.strip().rstrip("/")
                for origin in value.split(",")
                if origin.strip()
            ]
        return value

    @field_validator("ollama_host")
    @classmethod
    def _strip_trailing_slash(cls, value: str) -> str:
        return value.rstrip("/")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings, reading them on first use."""
    return Settings()
