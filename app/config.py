"""Typed application settings, read from environment variables or a local .env file."""

import logging
from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("slj.config")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    # Which tutor adapter to use. "mock" needs no key and is labelled demo mode in the UI.
    tutor_provider: Literal["mock", "claude", "openai", "groq"] = "mock"

    # Claude (Anthropic API). Server-side only. Never sent to the browser, never logged.
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-sonnet-5-5"
    # Tried once if the main model is busy (overloaded, 5xx or a rate limit).
    anthropic_fallback_model: str = "claude-sonnet-5"

    # OpenAI. Server-side only. Never sent to the browser, never logged.
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-5-mini"
    # Tried once if the main model is busy or not available to this key.
    openai_fallback_model: str = "gpt-4.1-mini"
    openai_base_url: str = "https://api.openai.com/v1"

    # Groq (it speaks the same API as OpenAI). Server-side only. Never sent to the browser.
    groq_api_key: SecretStr | None = None
    groq_model: str = "openai/gpt-oss-120b"
    groq_fallback_model: str = "llama-3.3-70b-versatile"
    groq_base_url: str = "https://api.groq.com/openai/v1"

    # Demo accounts (nickname + PIN). A SQLite file; the free Render plan wipes it on every restart,
    # and the browser keeps a backup copy that restores the account.
    slj_db_path: str = "data/slj-demo.sqlite3"

    @property
    def claude_key_configured(self) -> bool:
        return bool(self.anthropic_api_key and self.anthropic_api_key.get_secret_value().strip())

    @property
    def openai_key_configured(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key.get_secret_value().strip())

    @property
    def groq_key_configured(self) -> bool:
        return bool(self.groq_api_key and self.groq_api_key.get_secret_value().strip())

    @property
    def tutor_identity(self) -> tuple[str, bool, str]:
        """The provider in use, whether its key is set, and its model."""
        if self.tutor_provider == "claude":
            return "claude", self.claude_key_configured, self.anthropic_model
        if self.tutor_provider == "openai":
            return "openai", self.openai_key_configured, self.openai_model
        if self.tutor_provider == "groq":
            return "groq", self.groq_key_configured, self.groq_model
        return "mock", False, ""

    @field_validator("tutor_provider", mode="before")
    @classmethod
    def _retired_provider(cls, value: object) -> object:
        """Gemini was removed on 30 Dec 2026. A host still set to it gets the demo tutor and a
        warning, so an old setting cannot stop the app from starting."""
        if isinstance(value, str) and value.strip().lower() == "gemini":
            logger.warning("TUTOR_PROVIDER=gemini is no longer supported: using the demo tutor")
            return "mock"
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
