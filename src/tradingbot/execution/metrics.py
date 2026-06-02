"""Backtest performance metrics."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import pandas as pd


@dataclass(frozen=True)
class Metrics:
    total_return: float
    max_drawdown: float  # negative fraction (e.g. -0.12 = -12%)
    win_rate: float
    num_trades: int
    final_equity: float

    def as_dict(self) -> dict[str, float]:
        return {
            "total_return": self.total_return,
            "max_drawdown": self.max_drawdown,
            "win_rate": self.win_rate,
            "num_trades": float(self.num_trades),
            "final_equity": self.final_equity,
        }


def compute_metrics(equity_curve: pd.Series, closed_trade_pnls: list[Decimal]) -> Metrics:
    """Return total return, max drawdown, win rate, trade count, and final equity."""
    if len(equity_curve) == 0:
        return Metrics(0.0, 0.0, 0.0, 0, 0.0)

    start = float(equity_curve.iloc[0])
    end = float(equity_curve.iloc[-1])
    total_return = (end / start - 1.0) if start else 0.0

    running_max = equity_curve.cummax()
    drawdowns = equity_curve / running_max - 1.0
    max_drawdown = float(drawdowns.min())

    n = len(closed_trade_pnls)
    wins = sum(1 for p in closed_trade_pnls if p > 0)
    win_rate = (wins / n) if n else 0.0

    return Metrics(
        total_return=total_return,
        max_drawdown=max_drawdown,
        win_rate=win_rate,
        num_trades=n,
        final_equity=end,
    )
