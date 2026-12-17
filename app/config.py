"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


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
