"""Phase 2 strategy tests: single-indicator strategies emit BUY/SELL/HOLD through the interface."""

from __future__ import annotations

import pandas as pd
import pytest

from tradingbot.enums import Signal
from tradingbot.strategies import (
    MovingAverageCrossover,
    RsiThreshold,
    Strategy,
    StrategyContext,
)


def ctx(closes: list[float], symbol: str = "AAPL") -> StrategyContext:
    n = len(closes)
    index = pd.date_range("2026-01-01", periods=n, freq="D", tz="UTC")
    close = pd.Series(closes, index=index, dtype="float64")
    frame = pd.DataFrame(
        {
            "open": close,
            "high": close,
            "low": close,
            "close": close,
            "volume": pd.Series([1000.0] * n, index=index),
        }
    )
    return StrategyContext(symbol=symbol, bars=frame)


# --- MovingAverageCrossover -----------------------------------------------------------------


def test_ma_crossover_is_a_strategy() -> None:
    assert isinstance(MovingAverageCrossover(), Strategy)
    assert MovingAverageCrossover(fast=2, slow=3, ma="sma").name == "ma_crossover(sma,2,3)"


def test_ma_crossover_buy_on_golden_cross() -> None:
    strat = MovingAverageCrossover(fast=2, slow=3, ma="sma")
    # sma2 crosses from below to above sma3 on the last bar.
    assert strat(ctx([20, 18, 16, 14, 12, 20])) is Signal.BUY


def test_ma_crossover_sell_on_death_cross() -> None:
    strat = MovingAverageCrossover(fast=2, slow=3, ma="sma")
    assert strat(ctx([12, 14, 16, 18, 20, 12])) is Signal.SELL


def test_ma_crossover_hold_when_no_cross() -> None:
    strat = MovingAverageCrossover(fast=2, slow=3, ma="sma")
    assert strat(ctx([1, 2, 3, 4, 5, 6])) is Signal.HOLD


def test_ma_crossover_holds_during_warmup() -> None:
    strat = MovingAverageCrossover(fast=2, slow=3, ma="sma")  # min_bars = 4
    assert strat(ctx([1, 2, 3])) is Signal.HOLD


def test_ma_crossover_validation() -> None:
    with pytest.raises(ValueError):
        MovingAverageCrossover(fast=50, slow=20)
    with pytest.raises(ValueError):
        MovingAverageCrossover(ma="wma")  # type: ignore[arg-type]


# --- RsiThreshold ---------------------------------------------------------------------------


def test_rsi_threshold_is_a_strategy() -> None:
    assert isinstance(RsiThreshold(), Strategy)


def test_rsi_threshold_sell_when_overbought() -> None:
    strat = RsiThreshold(period=5, oversold=30, overbought=70)
    assert strat(ctx([float(i) for i in range(1, 20)])) is Signal.SELL  # RSI -> 100


def test_rsi_threshold_buy_when_oversold() -> None:
    strat = RsiThreshold(period=5, oversold=30, overbought=70)
    assert strat(ctx([float(i) for i in range(20, 1, -1)])) is Signal.BUY  # RSI -> 0


def test_rsi_threshold_hold_in_band() -> None:
    strat = RsiThreshold(period=5, oversold=30, overbought=70)
    # Alternating +1/-1 moves drive RSI toward ~50 (inside the band).
    alternating = [10.0 + (i % 2) for i in range(30)]
    assert strat(ctx(alternating)) is Signal.HOLD


def test_rsi_threshold_validation() -> None:
    with pytest.raises(ValueError):
        RsiThreshold(oversold=70, overbought=30)
    with pytest.raises(ValueError):
        RsiThreshold(period=0)
