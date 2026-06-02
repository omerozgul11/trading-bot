"""Typed configuration & secrets (ADR-005).

Settings load from environment / `.env` with the ``TRADINGBOT_`` prefix. Secrets never live in
code or git — only ``.env.example`` is committed. ``TRADINGBOT_MODE`` selects paper (default) vs
live; live is hard-gated elsewhere (ADR-008) and additionally requires credentials here.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from tradingbot.enums import Mode

# Re-exported for callers that import Mode from config (it canonically lives in enums.py).
__all__ = ["LIVE_BASE_URL", "PAPER_BASE_URL", "Mode", "Settings", "load_settings"]

PAPER_BASE_URL = "https://paper-api.alpaca.markets"
LIVE_BASE_URL = "https://api.alpaca.markets"


class Settings(BaseSettings):
    """Validated application settings. Fields mirror ``.env.example``."""

    model_config = SettingsConfigDict(
        env_prefix="TRADINGBOT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    # --- Mode ---
    mode: Mode = Mode.PAPER

    # --- Alpaca credentials ---
    alpaca_api_key: str = ""
    alpaca_api_secret: str = ""
    alpaca_base_url: str = PAPER_BASE_URL

    # --- Risk defaults (fractions of equity; conservative — see 04-risk-and-safety.md) ---
    max_position_pct: float = Field(default=0.05, gt=0.0, le=1.0)
    risk_per_trade_pct: float = Field(default=0.01, gt=0.0, le=1.0)
    daily_loss_limit_pct: float = Field(default=0.03, gt=0.0, le=1.0)
    max_drawdown_pct: float = Field(default=0.10, gt=0.0, le=1.0)

    # --- Persistence ---
    db_path: Path = Path("data/tradingbot.db")

    # --- Logging ---
    log_level: str = "INFO"
    log_json: bool = True

    # --- Notifications (optional) ---
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    @property
    def is_live(self) -> bool:
        return self.mode is Mode.LIVE

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, v: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in allowed:
            raise ValueError(f"log_level must be one of {sorted(allowed)}, got {v!r}")
        return upper

    @model_validator(mode="after")
    def _check_live_consistency(self) -> Settings:
        """Fail closed: live mode demands credentials and a non-paper base URL."""
        if self.is_live:
            if not (self.alpaca_api_key and self.alpaca_api_secret):
                raise ValueError("live mode requires TRADINGBOT_ALPACA_API_KEY and _API_SECRET")
            if self.alpaca_base_url == PAPER_BASE_URL:
                raise ValueError(
                    "live mode is set but alpaca_base_url points at the paper endpoint; "
                    f"set TRADINGBOT_ALPACA_BASE_URL={LIVE_BASE_URL}"
                )
        return self


def load_settings() -> Settings:
    """Construct :class:`Settings` from the environment / ``.env``."""
    return Settings()
