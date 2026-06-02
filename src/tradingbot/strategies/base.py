"""Strategy engine base (01-architecture.md §5).

One ``Strategy`` interface serves single-indicator, composite/multi-factor, and algorithmic
strategies alike — they all consume a :class:`StrategyContext` (bar history) and emit a
:class:`~tradingbot.enums.Signal`. This uniformity is what lets aggregation, risk, and backtest
treat every strategy identically.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import pandas as pd

from tradingbot.enums import Signal


@dataclass(frozen=True)
class StrategyContext:
    """Inputs to a strategy decision: a symbol and its OHLCV history (oldest→newest).

    ``bars`` is a timestamp-indexed DataFrame with at least open/high/low/close/volume columns,
    as produced by :func:`tradingbot.data.bars_to_frame`. The most recent bar is the last row.
    """

    symbol: str
    bars: pd.DataFrame

    def __len__(self) -> int:
        return len(self.bars)

    @property
    def close(self) -> pd.Series:
        return self.bars["close"]

    @property
    def high(self) -> pd.Series:
        return self.bars["high"]

    @property
    def low(self) -> pd.Series:
        return self.bars["low"]

    @property
    def volume(self) -> pd.Series:
        return self.bars["volume"]


class Strategy(ABC):
    """Abstract strategy: turn a context into a BUY/SELL/HOLD signal."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable identifier used in logs, aggregation weights, and idempotency keys."""

    @property
    def min_bars(self) -> int:
        """Bars required before the strategy can produce a non-HOLD signal (warmup)."""
        return 1

    @abstractmethod
    def generate_signal(self, ctx: StrategyContext) -> Signal:
        """Emit a signal for the latest bar in ``ctx``. Return HOLD when undecided."""

    def __call__(self, ctx: StrategyContext) -> Signal:
        if len(ctx) < self.min_bars:
            return Signal.HOLD
        return self.generate_signal(ctx)


def crossed_above(fast: pd.Series, slow: pd.Series) -> bool:
    """True if ``fast`` crossed from at/below ``slow`` to strictly above on the latest bar."""
    if len(fast) < 2 or len(slow) < 2:
        return False
    f_prev, f_now = fast.iloc[-2], fast.iloc[-1]
    s_prev, s_now = slow.iloc[-2], slow.iloc[-1]
    if pd.isna(f_prev) or pd.isna(f_now) or pd.isna(s_prev) or pd.isna(s_now):
        return False
    return bool(f_prev <= s_prev and f_now > s_now)


def crossed_below(fast: pd.Series, slow: pd.Series) -> bool:
    """True if ``fast`` crossed from at/above ``slow`` to strictly below on the latest bar."""
    if len(fast) < 2 or len(slow) < 2:
        return False
    f_prev, f_now = fast.iloc[-2], fast.iloc[-1]
    s_prev, s_now = slow.iloc[-2], slow.iloc[-1]
    if pd.isna(f_prev) or pd.isna(f_now) or pd.isna(s_prev) or pd.isna(s_now):
        return False
    return bool(f_prev >= s_prev and f_now < s_now)
