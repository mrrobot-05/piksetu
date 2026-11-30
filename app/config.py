"""Application configuration loaded from environment / .env."""

from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    """Runtime settings. No network calls are made here."""

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = "development"
    database_url: str = "sqlite:///./piksetu.db"
    sie_api_key: str = ""
    sie_base_url: str = "https://api.superlinked.com"
    sie_enabled: bool = True
    sie_timeout_s: int = 900
    max_upload_mb: int = 10
    log_level: str = "INFO"
    app_version: str = "0.1.0"

    @property
    def is_sqlite(self) -> bool:
        """True when the configured database URL points at SQLite."""
        return self.database_url.lower().startswith("sqlite")

    @model_validator(mode="after")
    def _ensure_sqlite_parent_exists(self) -> "Settings":
        if self.is_sqlite:
            database = make_url(self.database_url).database
            if database and database != ":memory:":
                Path(database).expanduser().parent.mkdir(parents=True, exist_ok=True)
        return self


settings = Settings()


def sie_configured() -> bool:
    """Report whether SIE credentials/endpoint are configured.

    This is a pure local check: it never contacts SIE and never spends credits.
    """
    custom_endpoint = bool(
        settings.sie_base_url and settings.sie_base_url != "https://api.superlinked.com"
    )
    return settings.sie_enabled and (bool(settings.sie_api_key) or custom_endpoint)
