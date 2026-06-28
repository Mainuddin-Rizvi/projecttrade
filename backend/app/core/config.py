"""Central configuration.

Every *application-level* runtime value comes from the environment (loaded from
`.env` in local dev, or real environment variables in Docker): connection strings,
market hours, and feature toggles. Per-account broker credentials (FYERS client_id/
secret, Shoonya vendor_code/TOTP, etc.) are **not** here — they live encrypted in the
`broker_accounts` table (see `app/core/security.py`) so each person's identity is a
database row, not a server-wide env var.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---- App ----
    app_name: str = "SMA Trading & Co"
    app_version: str = "1.0.0"
    environment: str = Field(default="development")
    debug: bool = Field(default=True)
    api_prefix: str = "/api"
    # Comma-separated list of allowed CORS origins for the React frontend.
    cors_origins: str = Field(default="http://localhost:5173,http://127.0.0.1:5173")
    # Where the React dashboard is actually served (the backend itself has no UI at
    # "/" — it's API-only). Used only to link back to the dashboard after a FYERS
    # OAuth callback finishes. Override if you're not on the default local ports
    # (e.g. behind a Cloudflare tunnel).
    frontend_url: str = Field(default="http://localhost:8080")

    # ---- Database (PostgreSQL) ----
    postgres_host: str = Field(default="localhost")
    postgres_port: int = Field(default=5432)
    postgres_db: str = Field(default="sma_trading")
    postgres_user: str = Field(default="sma")
    postgres_password: str = Field(default="sma_password")
    # Optional full override; if set, takes precedence over the discrete parts.
    database_url: str = Field(default="")

    # ---- Security ----
    # Fernet key used to encrypt broker credentials at rest. Generate with:
    #   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    credential_encryption_key: str = Field(default="")

    # ---- Seeding ----
    # When true, an idempotent demo user + the two reference strategies are seeded
    # on startup if the database is empty. Set false for a clean multi-user install.
    seed_demo: bool = Field(default=True)
    seed_demo_user_id: str = Field(default="operator")
    seed_demo_user_name: str = Field(default="Operator")

    # ---- Market session (IST) ----
    market_open_time: str = Field(default="09:15")
    market_close_time: str = Field(default="15:30")
    market_weekdays_only: bool = Field(default=True)

    # ---- Defaults (config-driven, not hardcoded in logic) ----
    default_capital: float = Field(default=50000)
    # Capital ladder offered in the UI selector.
    capital_ladder: str = Field(
        default="10000,20000,50000,100000,200000,500000,1000000,5000000,10000000"
    )
    default_max_daily_loss: float = Field(default=5000)
    default_max_trades_per_day: int = Field(default=50)
    default_max_order_qty: int = Field(default=1000)

    # ---- INDstocks ----
    indstocks_api_token: str = Field(default="")
    indstocks_api_base_url: str = Field(default="")
    indstocks_websocket_url: str = Field(default="")
    indstocks_static_ip: str = Field(default="")

    # ---- Telegram ----
    telegram_bot_token: str = Field(default="")
    telegram_api_id: int = Field(default=0)
    telegram_api_hash: str = Field(default="")
    telegram_default_channel: str = Field(default="smatradingsl11")

    # ---- Runtime data dir (token files, telethon session, symbol cache) ----
    data_dir: str = Field(default="/app/data")

    @computed_field  # type: ignore[misc]
    @property
    def sqlalchemy_database_uri(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def capital_ladder_list(self) -> list[float]:
        return [float(v.strip()) for v in self.capital_ladder.split(",") if v.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
