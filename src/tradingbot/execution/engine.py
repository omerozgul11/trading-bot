"""The single execution engine (01-architecture.md §1, ADR-002).

ONE decision loop drives both backtest and live: Data → Strategies → Aggregation → Risk → Broker.
Backtest vs live differ only in the injected ``DataProvider``/``Broker`` — never in strategy,
aggregation, risk, or decision logic. That is what guarantees backtest == live parity.

``decide(ctx)`` is the broker-independent decision unit a live loop calls per new bar;
``run_backtest`` simply calls it over an expanding window of historical bars. When a ``RiskManager``
is supplied it sizes/gates every order (fail closed); otherwise a plain ``SizingPolicy`` is used.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal

import pandas as pd

from tradingbot.aggregation.base import SignalAggregator, StrategyVote
from tradingbot.brokers.base import BrokerInterface, OrderRequest
from tradingbot.brokers.simulated import SimulatedBroker
from tradingbot.enums import Signal
from tradingbot.execution.idempotency import make_client_order_id
from tradingbot.execution.metrics import Metrics, compute_metrics
from tradingbot.execution.sizing import FixedFractionSizing, SizingPolicy
from tradingbot.risk.manager import RiskManager
from tradingbot.strategies.base import Strategy, StrategyContext


@dataclass(frozen=True)
class Decision:
    timestamp: datetime
    signal: Signal
    price: float


@dataclass(frozen=True)
class BacktestResult:
    decisions: list[Decision]
    equity_curve: pd.Series
    metrics: Metrics


class Engine:
    """Runs strategies through aggregation and sizing into broker orders."""

    def __init__(
        self,
        broker: BrokerInterface,
        strategies: list[Strategy],
        aggregator: SignalAggregator | None = None,
        sizing: SizingPolicy | None = None,
        risk: RiskManager | None = None,
        name: str = "engine",
    ) -> None:
        if not strategies:
            raise ValueError("at least one strategy is required")
        if aggregator is None and len(strategies) != 1:
            raise ValueError("aggregator is required when running more than one strategy")
        self._broker = broker
        self._strategies = strategies
        self._aggregator = aggregator
        self._risk = risk
        self._sizing: SizingPolicy = sizing if sizing is not None else FixedFractionSizing()
        self._name = name

    @property
    def warmup(self) -> int:
        """Bars needed before any strategy can act."""
        return max(s.min_bars for s in self._strategies)

    def decide(self, ctx: StrategyContext) -> Signal:
        """Broker-independent decision for the latest bar in ``ctx`` (the live/backtest unit)."""
        if self._aggregator is None:
            return self._strategies[0](ctx)
        votes = [StrategyVote(s.name, s(ctx)) for s in self._strategies]
        return self._aggregator.reconcile(votes)

    def execute(self, symbol: str, bar_ts: datetime, signal: Signal, price: Decimal) -> None:
        """Turn a signal into a deduped order via the risk manager (or sizing) and submit it."""
        account = self._broker.get_account()
        position = self._broker.get_position(symbol)

        request: OrderRequest | None
        if self._risk is not None:
            decision = self._risk.evaluate(symbol, signal, price, account, position)
            request = decision.order if decision.approved else None
        else:
            request = self._sizing.order_for(symbol, signal, account.equity, position, price)

        if request is None:
            return
        client_order_id = make_client_order_id(self._name, symbol, bar_ts, request.side.value)
        self._broker.submit_order(replace(request, client_order_id=client_order_id))

    def run_backtest(
        self,
        symbol: str,
        bars: pd.DataFrame,
        warmup: int | None = None,
    ) -> BacktestResult:
        """Drive the engine bar-by-bar over ``bars`` and report decisions + metrics."""
        if not isinstance(self._broker, SimulatedBroker):
            raise TypeError("run_backtest requires a SimulatedBroker")
        start = warmup if warmup is not None else self.warmup

        decisions: list[Decision] = []
        equities: list[float] = []
        timestamps: list[datetime] = []

        for i in range(len(bars)):
            window = bars.iloc[: i + 1]
            ts = window.index[-1]
            price = Decimal(str(window["close"].iloc[-1]))
            self._broker.set_price(symbol, price)  # mark before valuation/fills

            equity = self._broker.get_account().equity
            if self._risk is not None:
                # Drives the kill switch + daily-loss baseline before any entry decision.
                self._risk.update_equity(equity, day=ts.date())

            if i + 1 >= start:
                signal = self.decide(StrategyContext(symbol=symbol, bars=window))
                decisions.append(Decision(timestamp=ts, signal=signal, price=float(price)))
                self.execute(symbol, ts, signal, price)

            equities.append(float(self._broker.get_account().equity))
            timestamps.append(ts)

        equity_curve = pd.Series(equities, index=pd.DatetimeIndex(timestamps), name="equity")
        metrics = compute_metrics(equity_curve, self._broker.closed_trade_pnls)
        return BacktestResult(decisions=decisions, equity_curve=equity_curve, metrics=metrics)
