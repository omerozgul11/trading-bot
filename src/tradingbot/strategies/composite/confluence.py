"""Rule-based confluence composite strategy."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from tradingbot.enums import Signal
from tradingbot.strategies.base import Strategy, StrategyContext
from tradingbot.strategies.composite.factors import Factor

ConfluenceMode = Literal["all", "majority"]


class ConfluenceStrategy(Strategy):
    """Combine several factors into one decision by agreement.

    ``mode="all"`` (unanimous): BUY only if every factor votes BUY, SELL only if every factor
    votes SELL — the canonical "enter only if trend, momentum, and volume all confirm".
    ``mode="majority"`` lets the side with more votes win (HOLD abstains; ties → HOLD).
    """

    def __init__(self, factors: Sequence[Factor], mode: ConfluenceMode = "all") -> None:
        if not factors:
            raise ValueError("at least one factor is required")
        if mode not in ("all", "majority"):
            raise ValueError("mode must be 'all' or 'majority'")
        self._factors = list(factors)
        self._mode = mode

    @property
    def name(self) -> str:
        inner = "+".join(f.name for f in self._factors)
        return f"confluence[{self._mode}]({inner})"

    @property
    def min_bars(self) -> int:
        return max(f.min_bars for f in self._factors)

    def generate_signal(self, ctx: StrategyContext) -> Signal:
        votes = [f.evaluate(ctx) for f in self._factors]
        if self._mode == "all":
            if all(v is Signal.BUY for v in votes):
                return Signal.BUY
            if all(v is Signal.SELL for v in votes):
                return Signal.SELL
            return Signal.HOLD

        buys = votes.count(Signal.BUY)
        sells = votes.count(Signal.SELL)
        if buys > sells:
            return Signal.BUY
        if sells > buys:
            return Signal.SELL
        return Signal.HOLD
