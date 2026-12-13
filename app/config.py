"""Typed application settings, read from environment variables or a local .env file."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    # Which tutor adapter to use. "mock" needs no key and is labelled demo mode in the UI.
    tutor_provider: Literal["mock", "gemini", "claude"] = "mock"
    # Server-side only. Never sent to the browser, never logged.
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.1-flash-lite"
    # Tried once if the main model is busy (503, 504 or a rate limit).
    gemini_fallback_model: str = "gemini-3.5-flash-lite"

    # Claude (Anthropic API). Server-side only. Never sent to the browser, never logged.
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-sonnet-5-5"
    # Tried once if the main model is busy (overloaded, 5xx or a rate limit).
    anthropic_fallback_model: str = "claude-sonnet-5"

    # Demo accounts (nickname + PIN). A SQLite file; the free Render plan wipes it on every restart,
    # and the browser keeps a backup copy that restores the account.
    slj_db_path: str = "data/slj-demo.sqlite3"

    @property
    def claude_key_configured(self) -> bool:
        return bool(self.anthropic_api_key and self.anthropic_api_key.get_secret_value().strip())

    @property
    def gemini_key_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.get_secret_value().strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
