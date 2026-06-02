"""Phase 0 config tests — defaults, validation, and fail-closed live gating (ADR-005/008)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from tradingbot.config import LIVE_BASE_URL, PAPER_BASE_URL, Mode, Settings


def _settings(**overrides: object) -> Settings:
    """Build Settings ignoring the real environment / .env (pass everything explicitly)."""
    base: dict[str, object] = {
        "mode": Mode.PAPER,
        "alpaca_api_key": "",
        "alpaca_api_secret": "",
        "alpaca_base_url": PAPER_BASE_URL,
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)  # type: ignore[call-arg]


def test_defaults_are_paper_and_conservative() -> None:
    s = _settings()
    assert s.mode is Mode.PAPER
    assert s.is_live is False
    assert s.alpaca_base_url == PAPER_BASE_URL
    assert 0 < s.max_position_pct <= 1
    assert s.max_position_pct == 0.05
    assert s.risk_per_trade_pct == 0.01
    assert s.daily_loss_limit_pct == 0.03
    assert s.max_drawdown_pct == 0.10


def test_risk_fractions_must_be_within_unit_interval() -> None:
    with pytest.raises(ValidationError):
        _settings(max_position_pct=1.5)
    with pytest.raises(ValidationError):
        _settings(risk_per_trade_pct=0.0)


def test_log_level_is_normalized_and_validated() -> None:
    assert _settings(log_level="info").log_level == "INFO"
    with pytest.raises(ValidationError):
        _settings(log_level="LOUD")


def test_live_mode_requires_credentials() -> None:
    with pytest.raises(ValidationError):
        _settings(mode=Mode.LIVE, alpaca_base_url=LIVE_BASE_URL)


def test_live_mode_rejects_paper_base_url() -> None:
    with pytest.raises(ValidationError):
        _settings(
            mode=Mode.LIVE,
            alpaca_api_key="k",
            alpaca_api_secret="s",
            alpaca_base_url=PAPER_BASE_URL,
        )


def test_valid_live_config_constructs() -> None:
    s = _settings(
        mode=Mode.LIVE,
        alpaca_api_key="k",
        alpaca_api_secret="s",
        alpaca_base_url=LIVE_BASE_URL,
    )
    assert s.is_live is True
