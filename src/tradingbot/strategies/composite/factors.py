"""Directional factors for composite strategies.

A ``Factor`` reduces one indicator to a *state* vote (BUY/SELL/HOLD) for the latest bar — unlike a
single-indicator Strategy, which emits event signals (e.g. only on a crossover bar). Composites
combine several factors. Factors import indicator functions; they never reimplement the math.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd

from tradingbot.enums import Signal
from tradingbot.indicators.momentum import rsi
from tradingbot.indicators.trend import ema, macd, sma
from tradingbot.indicators.volume import vwap
from tradingbot.strategies.base import StrategyContext


class Factor(ABC):
    """A single indicator's directional vote for the latest bar."""

    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    def min_bars(self) -> int:
        return 1

    @abstractmethod
    def evaluate(self, ctx: StrategyContext) -> Signal:
        """Return BUY/SELL/HOLD for the latest bar (HOLD when undecided or warming up)."""


class TrendFactor(Factor):
    """Trend state from a fast/slow moving-average relationship."""

    def __init__(self, fast: int = 20, slow: int = 50, ma: str = "ema") -> None:
        if fast >= slow:
            raise ValueError("fast must be < slow")
        if ma not in ("sma", "ema"):
            raise ValueError("ma must be 'sma' or 'ema'")
        self._fast, self._slow, self._ma = fast, slow, ma
        self._fn = sma if ma == "sma" else ema

    @property
    def name(self) -> str:
        return f"trend({self._ma},{self._fast},{self._slow})"

    @property
    def min_bars(self) -> int:
        return self._slow

    def evaluate(self, ctx: StrategyContext) -> Signal:
        fast = self._fn(ctx.close, self._fast).iloc[-1]
        slow = self._fn(ctx.close, self._slow).iloc[-1]
        if pd.isna(fast) or pd.isna(slow) or fast == slow:
            return Signal.HOLD
        return Signal.BUY if fast > slow else Signal.SELL


class RsiFactor(Factor):
    """Momentum state from RSI relative to a midline (default 50)."""

    def __init__(self, period: int = 14, midline: float = 50.0) -> None:
        if not 0 < midline < 100:
            raise ValueError("midline must be in (0, 100)")
        self._period, self._midline = period, midline

    @property
    def name(self) -> str:
        return f"rsi_momentum({self._period},{self._midline:g})"

    @property
    def min_bars(self) -> int:
        return self._period + 1

    def evaluate(self, ctx: StrategyContext) -> Signal:
        value = rsi(ctx.close, self._period).iloc[-1]
        if pd.isna(value) or value == self._midline:
            return Signal.HOLD
        return Signal.BUY if value > self._midline else Signal.SELL


class MacdFactor(Factor):
    """Momentum state from the sign of the MACD histogram."""

    def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9) -> None:
        self._fast, self._slow, self._signal = fast, slow, signal

    @property
    def name(self) -> str:
        return f"macd({self._fast},{self._slow},{self._signal})"

    @property
    def min_bars(self) -> int:
        return self._slow + self._signal

    def evaluate(self, ctx: StrategyContext) -> Signal:
        hist = macd(ctx.close, self._fast, self._slow, self._signal).histogram.iloc[-1]
        if pd.isna(hist) or hist == 0:
            return Signal.HOLD
        return Signal.BUY if hist > 0 else Signal.SELL


class VwapFactor(Factor):
    """Volume-confirmation state from price vs VWAP."""

    @property
    def name(self) -> str:
        return "vwap"

    def evaluate(self, ctx: StrategyContext) -> Signal:
        vw = vwap(ctx.high, ctx.low, ctx.close, ctx.volume).iloc[-1]
        price = ctx.close.iloc[-1]
        if pd.isna(vw) or price == vw:
            return Signal.HOLD
        return Signal.BUY if price > vw else Signal.SELL
