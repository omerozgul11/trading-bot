"""Phase 4 engine tests: backtest over single/composite/aggregated configs, metrics, and PARITY."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pandas as pd
import pytest

from tradingbot.aggregation import VotingAggregator
from tradingbot.brokers.simulated import SimulatedBroker
from tradingbot.data import DataProvider
from tradingbot.data.base import Bar, BarTimeframe
from tradingbot.data.historical import HistoricalDataProvider
from tradingbot.execution.engine import Engine
from tradingbot.execution.metrics import compute_metrics
from tradingbot.strategies import (
    ConfluenceStrategy,
    MovingAverageCrossover,
    RsiFactor,
    RsiThreshold,
    StrategyContext,
    TrendFactor,
    VwapFactor,
)


def make_bars(closes: list[float]) -> pd.DataFrame:
    n = len(closes)
    index = pd.date_range("2024-01-01", periods=n, freq="D", tz="UTC")
    close = pd.Series(closes, index=index, dtype="float64")
    return pd.DataFrame(
        {
            "open": close,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": pd.Series([1_000_000.0] * n, index=index),
        }
    )


def triangle_bars() -> pd.DataFrame:
    """Decline, then rise, then fall.

    The leading decline keeps the fast MA below the slow one through warmup, so the golden cross
    lands *after* warmup (recorded as a BUY) and the later death cross closes the trade. This is
    needed because crossover strategies emit events, not state — a cross during warmup is missed.
    """
    decline = [float(x) for x in range(50, 29, -1)]  # 50 -> 30
    rise = [float(x) for x in range(30, 81)]  # 30 -> 80
    fall = [float(x) for x in range(80, 39, -1)]  # 80 -> 40
    return make_bars(decline + rise + fall)


# --- metrics --------------------------------------------------------------------------------


def test_compute_metrics() -> None:
    index = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
    equity = pd.Series([100.0, 110.0, 90.0, 120.0], index=index)
    m = compute_metrics(equity, [Decimal(5), Decimal(-3), Decimal(2)])
    assert m.total_return == pytest.approx(0.2)
    assert m.max_drawdown == pytest.approx(90.0 / 110.0 - 1.0)
    assert m.win_rate == pytest.approx(2.0 / 3.0)
    assert m.num_trades == 3


# --- historical provider --------------------------------------------------------------------


def test_historical_provider_conforms() -> None:
    bars = [
        Bar("AAPL", datetime(2024, 1, d, tzinfo=UTC), 1, 1, 1, float(d), 1) for d in range(1, 6)
    ]
    provider = HistoricalDataProvider({"AAPL": bars})
    assert isinstance(provider, DataProvider)
    got = provider.get_history("AAPL", BarTimeframe.DAY_1, datetime(2024, 1, 2, tzinfo=UTC))
    assert [b.close for b in got] == [2.0, 3.0, 4.0, 5.0]
    latest = provider.get_latest_bar("AAPL", BarTimeframe.DAY_1)
    assert latest is not None and latest.close == 5.0


# --- engine: configs run ---------------------------------------------------------------------


def test_single_strategy_backtests() -> None:
    engine = Engine(SimulatedBroker(100_000), [MovingAverageCrossover(5, 20, "sma")])
    result = engine.run_backtest("AAPL", triangle_bars())
    assert result.metrics.num_trades >= 1
    assert len(result.decisions) > 0
    assert result.metrics.final_equity > 0


def test_composite_strategy_backtests() -> None:
    composite = ConfluenceStrategy(
        [TrendFactor(10, 30), RsiFactor(14), VwapFactor()], mode="all"
    )
    result = Engine(SimulatedBroker(100_000), [composite]).run_backtest("AAPL", triangle_bars())
    assert result.metrics.final_equity > 0


def test_aggregated_strategies_backtest() -> None:
    engine = Engine(
        SimulatedBroker(100_000),
        [MovingAverageCrossover(5, 20, "sma"), RsiThreshold(14)],
        aggregator=VotingAggregator(min_margin=1),
    )
    result = engine.run_backtest("AAPL", triangle_bars())
    assert len(result.decisions) > 0


def test_engine_requires_aggregator_for_multiple_strategies() -> None:
    with pytest.raises(ValueError):
        Engine(SimulatedBroker(), [MovingAverageCrossover(), RsiThreshold()])


# --- THE parity test: backtest decisions == incremental "live" decisions --------------------


def test_backtest_live_parity() -> None:
    bars = triangle_bars()

    backtest_engine = Engine(SimulatedBroker(100_000), [MovingAverageCrossover(5, 20, "sma")])
    bt = backtest_engine.run_backtest("AAPL", bars)
    backtest_signals = [(d.timestamp, d.signal) for d in bt.decisions]

    # "Live": the same broker-independent decision unit a live loop calls, fed bars one at a time.
    live_engine = Engine(SimulatedBroker(100_000), [MovingAverageCrossover(5, 20, "sma")])
    warmup = live_engine.warmup
    live_signals = []
    for i in range(len(bars)):
        if i + 1 >= warmup:
            ctx = StrategyContext("AAPL", bars.iloc[: i + 1])
            live_signals.append((bars.index[i], live_engine.decide(ctx)))

    assert backtest_signals == live_signals
    assert len(backtest_signals) > 0
