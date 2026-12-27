"""Settings, read from environment variables or a .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str = "postgresql+psycopg://localhost/invoice_desk"
    api_key: SecretStr = Field(min_length=16)
    """Required on purpose: the app must not start open to everyone by mistake."""

    max_upload_mb: int = 10
    extractor: Literal["rules"] = "rules"

    webhook_url: HttpUrl | None = None
    webhook_secret: SecretStr | None = None

    static_dir: Path | None = None
    """Folder with the built web app. Empty during development, where Vite serves it."""


@lru_cache
def get_settings() -> Settings:
    return Settings()
