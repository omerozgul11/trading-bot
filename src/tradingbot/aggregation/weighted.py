"""Weighted-score aggregation."""

from __future__ import annotations

from collections.abc import Sequence

from tradingbot.aggregation.base import SignalAggregator, StrategyVote, signal_score
from tradingbot.enums import Signal


class WeightedAggregator(SignalAggregator):
    """Weighted average of votes (BUY=+1, SELL=-1, HOLD=0), normalized to [-1, 1].

    ``score = sum(weight_i * dir_i) / sum(weight_i)``. ``score >= buy_threshold`` → BUY;
    ``score <= sell_threshold`` → SELL; otherwise HOLD. Zero total weight → HOLD.
    """

    def __init__(self, buy_threshold: float = 0.5, sell_threshold: float = -0.5) -> None:
        if not -1.0 <= sell_threshold < buy_threshold <= 1.0:
            raise ValueError("require -1 <= sell_threshold < buy_threshold <= 1")
        self._buy_threshold = buy_threshold
        self._sell_threshold = sell_threshold

    def reconcile(self, votes: Sequence[StrategyVote]) -> Signal:
        total_weight = sum(v.weight for v in votes)
        if total_weight <= 0:
            return Signal.HOLD
        score = sum(v.weight * signal_score(v.signal) for v in votes) / total_weight
        if score >= self._buy_threshold:
            return Signal.BUY
        if score <= self._sell_threshold:
            return Signal.SELL
        return Signal.HOLD
