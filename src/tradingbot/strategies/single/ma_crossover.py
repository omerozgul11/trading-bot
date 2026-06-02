"""Moving-average crossover strategy (SMA or EMA)."""

from __future__ import annotations

from typing import Literal

from tradingbot.enums import Signal
from tradingbot.indicators.trend import ema, sma
from tradingbot.strategies.base import (
    Strategy,
    StrategyContext,
    crossed_above,
    crossed_below,
)

MAType = Literal["sma", "ema"]


class MovingAverageCrossover(Strategy):
    """BUY when the fast MA crosses above the slow MA; SELL on the reverse cross; else HOLD."""

    def __init__(self, fast: int = 20, slow: int = 50, ma: MAType = "ema") -> None:
        if fast < 1 or slow < 1:
            raise ValueError("periods must be >= 1")
        if fast >= slow:
            raise ValueError("fast period must be < slow period")
        if ma not in ("sma", "ema"):
            raise ValueError("ma must be 'sma' or 'ema'")
        self._fast = fast
        self._slow = slow
        self._ma = ma
        self._ma_fn = sma if ma == "sma" else ema

    @property
    def name(self) -> str:
        return f"ma_crossover({self._ma},{self._fast},{self._slow})"

    @property
    def min_bars(self) -> int:
        return self._slow + 1

    def generate_signal(self, ctx: StrategyContext) -> Signal:
        close = ctx.close
        fast_ma = self._ma_fn(close, self._fast)
        slow_ma = self._ma_fn(close, self._slow)
        if crossed_above(fast_ma, slow_ma):
            return Signal.BUY
        if crossed_below(fast_ma, slow_ma):
            return Signal.SELL
        return Signal.HOLD
