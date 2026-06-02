"""Phase 3 composite-strategy tests: confluence + weighted scoring (logic stubs + real factors)."""

from __future__ import annotations

import pandas as pd
import pytest

from tradingbot.enums import Signal
from tradingbot.strategies import (
    ConfluenceStrategy,
    RsiFactor,
    Strategy,
    StrategyContext,
    TrendFactor,
    VwapFactor,
    WeightedScoreStrategy,
)
from tradingbot.strategies.composite.factors import Factor


class StubFactor(Factor):
    """A factor that always votes a fixed signal — isolates composite logic from indicator math."""

    def __init__(self, name: str, signal: Signal) -> None:
        self._name = name
        self._signal = signal

    @property
    def name(self) -> str:
        return self._name

    def evaluate(self, ctx: StrategyContext) -> Signal:
        return self._signal


def ctx(closes: list[float]) -> StrategyContext:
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
    return StrategyContext(symbol="AAPL", bars=frame)


EMPTY = ctx([1.0])


# --- ConfluenceStrategy logic (stubbed factors) ---------------------------------------------


def test_confluence_is_a_strategy() -> None:
    strat = ConfluenceStrategy([StubFactor("a", Signal.BUY)])
    assert isinstance(strat, Strategy)


def test_confluence_all_requires_unanimity() -> None:
    buy3 = ConfluenceStrategy(
        [StubFactor("a", Signal.BUY), StubFactor("b", Signal.BUY), StubFactor("c", Signal.BUY)],
        mode="all",
    )
    assert buy3.generate_signal(EMPTY) is Signal.BUY

    dissent = ConfluenceStrategy(
        [StubFactor("a", Signal.BUY), StubFactor("b", Signal.BUY), StubFactor("c", Signal.SELL)],
        mode="all",
    )
    assert dissent.generate_signal(EMPTY) is Signal.HOLD

    sell3 = ConfluenceStrategy(
        [StubFactor("a", Signal.SELL), StubFactor("b", Signal.SELL), StubFactor("c", Signal.SELL)],
        mode="all",
    )
    assert sell3.generate_signal(EMPTY) is Signal.SELL


def test_confluence_majority() -> None:
    maj = ConfluenceStrategy(
        [StubFactor("a", Signal.BUY), StubFactor("b", Signal.BUY), StubFactor("c", Signal.SELL)],
        mode="majority",
    )
    assert maj.generate_signal(EMPTY) is Signal.BUY

    tie = ConfluenceStrategy(
        [StubFactor("a", Signal.BUY), StubFactor("b", Signal.SELL), StubFactor("c", Signal.HOLD)],
        mode="majority",
    )
    assert tie.generate_signal(EMPTY) is Signal.HOLD


def test_confluence_validation() -> None:
    with pytest.raises(ValueError):
        ConfluenceStrategy([])
    with pytest.raises(ValueError):
        ConfluenceStrategy([StubFactor("a", Signal.BUY)], mode="bogus")  # type: ignore[arg-type]


# --- WeightedScoreStrategy logic (stubbed factors) ------------------------------------------


def test_weighted_score_thresholds() -> None:
    strat = WeightedScoreStrategy(
        [(StubFactor("a", Signal.BUY), 3.0), (StubFactor("b", Signal.SELL), 1.0)],
        buy_threshold=0.5,
        sell_threshold=-0.5,
    )
    assert strat.score(EMPTY) == pytest.approx(0.5)  # (3 - 1)/4
    assert strat.generate_signal(EMPTY) is Signal.BUY


def test_weighted_score_hold_in_band() -> None:
    strat = WeightedScoreStrategy(
        [(StubFactor("a", Signal.BUY), 2.0), (StubFactor("b", Signal.SELL), 1.0)],
    )
    assert strat.score(EMPTY) == pytest.approx(1.0 / 3.0)
    assert strat.generate_signal(EMPTY) is Signal.HOLD


def test_weighted_score_validation() -> None:
    with pytest.raises(ValueError):
        WeightedScoreStrategy([])
    with pytest.raises(ValueError):
        WeightedScoreStrategy([(StubFactor("a", Signal.BUY), -1.0)])
    with pytest.raises(ValueError):
        WeightedScoreStrategy([(StubFactor("a", Signal.BUY), 0.0)])


# --- Integration: a real composite over >=3 indicators --------------------------------------


def test_confluence_real_factors_uptrend_buys() -> None:
    # Trend (EMA), momentum (RSI), volume (VWAP) — three distinct indicators, one decision.
    strat = ConfluenceStrategy(
        [TrendFactor(fast=10, slow=30, ma="ema"), RsiFactor(period=14), VwapFactor()],
        mode="all",
    )
    uptrend = ctx([float(i) for i in range(1, 81)])
    assert strat(uptrend) is Signal.BUY


def test_confluence_real_factors_downtrend_sells() -> None:
    strat = ConfluenceStrategy(
        [TrendFactor(fast=10, slow=30, ma="ema"), RsiFactor(period=14), VwapFactor()],
        mode="all",
    )
    downtrend = ctx([float(i) for i in range(80, 0, -1)])
    assert strat(downtrend) is Signal.SELL


def test_composite_holds_during_warmup() -> None:
    strat = ConfluenceStrategy([TrendFactor(fast=10, slow=30)], mode="all")  # min_bars 30
    assert strat(ctx([float(i) for i in range(1, 10)])) is Signal.HOLD
