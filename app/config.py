"""Application configuration loaded from environment variables."""

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def resolve_database_path(raw_path: str) -> str:
    """Resolve the SQLite path, using /tmp on Vercel's read-only filesystem."""
    if raw_path == ":memory:":
        return raw_path
    if os.getenv("VERCEL") and not raw_path.startswith("/tmp"):
        return f"/tmp/{Path(raw_path).name}"
    return raw_path


class Settings(BaseSettings):
    """Runtime settings for the chat backend."""

    app_name: str = "Real-Time Chat Backend"
    database_path: str = "chat.db"
    max_message_length: int = 1000
    default_history_limit: int = 50

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
