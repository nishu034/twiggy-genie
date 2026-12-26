from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Twiggy + Genie API"
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = Field(default=f"sqlite:///{(BACKEND_ROOT / 'twiggy.db').as_posix()}")

    # Ephemeral fallback only for dev if unset; always set JWT_SECRET_KEY in production.
    jwt_secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    order_preview_ttl_seconds: int = 600
    high_value_order_threshold: float = 2000.0
    default_budget: float = 500.0

    ai_provider: str = "auto"  # "auto" | "gemini" | "local"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    simulator_enabled: bool = True
    simulator_interval_seconds: float = 15.0

    mcp_self_url: str = "http://127.0.0.1:8000/mcp"
    dataset_dir: str = str(PROJECT_ROOT / "data")

    @property
    def normalized_database_url(self) -> str:
        """Normalize postgres:// / postgresql:// URLs to SQLAlchemy psycopg3 dialect."""
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://"):]
        return url

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_dataset_dir(self) -> Path:
        p = Path(self.dataset_dir)
        if not p.is_absolute():
            p = (BACKEND_ROOT / p).resolve()
        return p


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
