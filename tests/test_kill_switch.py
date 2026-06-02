"""Phase 5 kill-switch tests: trips on drawdown, stays tripped, manual reset only."""

from __future__ import annotations

from decimal import Decimal

import pytest

from tradingbot.risk.kill_switch import KillSwitch


def test_validation() -> None:
    with pytest.raises(ValueError):
        KillSwitch(0.0)
    with pytest.raises(ValueError):
        KillSwitch(1.5)


def test_trips_when_drawdown_breaches_limit() -> None:
    ks = KillSwitch(0.10)
    assert ks.update(Decimal(100)) is False  # peak 100
    assert ks.update(Decimal(95)) is False  # -5%
    assert ks.update(Decimal(89)) is True  # -11% -> trip
    assert ks.is_tripped is True
    assert "drawdown" in ks.reason.lower()


def test_peak_tracks_new_highs_before_trip() -> None:
    ks = KillSwitch(0.10)
    ks.update(Decimal(100))
    ks.update(Decimal(120))  # new peak
    assert ks.peak_equity == Decimal(120)
    assert ks.update(Decimal(108)) is True  # -10% from 120 -> trip


def test_stays_tripped_after_recovery() -> None:
    ks = KillSwitch(0.10)
    ks.update(Decimal(100))
    ks.update(Decimal(80))  # trip
    assert ks.is_tripped
    assert ks.update(Decimal(1_000)) is True  # recovery does NOT clear the trip


def test_reset_requires_explicit_confirm() -> None:
    ks = KillSwitch(0.10)
    ks.update(Decimal(100))
    ks.update(Decimal(80))
    assert ks.is_tripped
    with pytest.raises(ValueError):
        ks.reset(confirm=False)
    ks.reset(confirm=True)
    assert ks.is_tripped is False
    assert ks.peak_equity is None


def test_zero_equity_trips() -> None:
    ks = KillSwitch(0.10)
    ks.update(Decimal(100))
    assert ks.update(Decimal(0)) is True
