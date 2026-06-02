"""Weighted-scoring composite strategy."""

from __future__ import annotations

from collections.abc import Sequence

from tradingbot.aggregation.base import signal_score
from tradingbot.enums import Signal
from tradingbot.strategies.base import Strategy, StrategyContext
from tradingbot.strategies.composite.factors import Factor


class WeightedScoreStrategy(Strategy):
    """Score several weighted factors into one decision.

    Each factor votes BUY(+1)/HOLD(0)/SELL(-1); the weighted average is normalized to [-1, 1].
    ``score >= buy_threshold`` → BUY; ``score <= sell_threshold`` → SELL; otherwise HOLD.
    """

    def __init__(
        self,
        weighted_factors: Sequence[tuple[Factor, float]],
        buy_threshold: float = 0.5,
        sell_threshold: float = -0.5,
    ) -> None:
        if not weighted_factors:
            raise ValueError("at least one weighted factor is required")
        if any(w < 0 for _, w in weighted_factors):
            raise ValueError("weights must be non-negative")
        if sum(w for _, w in weighted_factors) <= 0:
            raise ValueError("total weight must be positive")
        if not -1.0 <= sell_threshold < buy_threshold <= 1.0:
            raise ValueError("require -1 <= sell_threshold < buy_threshold <= 1")
        self._weighted_factors = list(weighted_factors)
        self._buy_threshold = buy_threshold
        self._sell_threshold = sell_threshold

    @property
    def name(self) -> str:
        inner = "+".join(f"{f.name}*{w:g}" for f, w in self._weighted_factors)
        return f"weighted_score({inner})"

    @property
    def min_bars(self) -> int:
        return max(f.min_bars for f, _ in self._weighted_factors)

    def score(self, ctx: StrategyContext) -> float:
        total = sum(w for _, w in self._weighted_factors)
        weighted = sum(w * signal_score(f.evaluate(ctx)) for f, w in self._weighted_factors)
        return weighted / total

    def generate_signal(self, ctx: StrategyContext) -> Signal:
        score = self.score(ctx)
        if score >= self._buy_threshold:
            return Signal.BUY
        if score <= self._sell_threshold:
            return Signal.SELL
        return Signal.HOLD
