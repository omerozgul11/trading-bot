"""RSI threshold strategy: buy oversold, sell overbought."""

from __future__ import annotations

import pandas as pd

from tradingbot.enums import Signal
from tradingbot.indicators.momentum import rsi
from tradingbot.strategies.base import Strategy, StrategyContext


class RsiThreshold(Strategy):
    """BUY when RSI is below ``oversold``; SELL when above ``overbought``; else HOLD."""

    def __init__(self, period: int = 14, oversold: float = 30.0, overbought: float = 70.0) -> None:
        if period < 1:
            raise ValueError("period must be >= 1")
        if not 0 < oversold < overbought < 100:
            raise ValueError("require 0 < oversold < overbought < 100")
        self._period = period
        self._oversold = oversold
        self._overbought = overbought

    @property
    def name(self) -> str:
        return f"rsi_threshold({self._period},{self._oversold:g},{self._overbought:g})"

    @property
    def min_bars(self) -> int:
        return self._period + 1

    def generate_signal(self, ctx: StrategyContext) -> Signal:
        value = rsi(ctx.close, self._period).iloc[-1]
        if pd.isna(value):
            return Signal.HOLD
        if value < self._oversold:
            return Signal.BUY
        if value > self._overbought:
            return Signal.SELL
        return Signal.HOLD
