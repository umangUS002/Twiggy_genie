"""Application settings loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = ROOT_DIR / "data"
DEFAULT_FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"


def normalize_database_url(raw_url: str) -> str:
    """Normalize Neon / Heroku style Postgres URLs for SQLAlchemy + psycopg v3."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and "+psycopg" not in url and "+asyncpg" not in url:
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Twiggy Genie"
    app_env: str = "development"
    database_url: str = "sqlite:///./twiggy_dev.db"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    public_base_url: str = "http://localhost:8000"
    allowed_hosts: str = "localhost:*,127.0.0.1:*"
    allowed_origins: str = (
        "http://localhost:5173,http://localhost:8000,"
        "http://127.0.0.1:5173,http://127.0.0.1:8000"
    )
    mcp_dns_rebinding_protection: bool = False
    enable_eval_token_endpoint: bool = True

    high_value_threshold_inr: float = 2000.0
    order_confirmation_ttl_seconds: int = 600
    order_stage_seconds: int = 35
    default_gst_rate: float = 0.05
    eval_token_ttl_hours: int = 72
    session_token_ttl_hours: int = 168

    enable_live_weather: bool = True
    data_dir: Path = DEFAULT_DATA_DIR
    frontend_dist_dir: Path = DEFAULT_FRONTEND_DIST

    @property
    def sqlalchemy_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    @property
    def is_sqlite(self) -> bool:
        return self.sqlalchemy_database_url.startswith("sqlite")

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def allowed_hosts_list(self) -> list[str]:
        return [h.strip() for h in self.allowed_hosts.split(",") if h.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
