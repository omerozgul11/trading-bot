"""Majority-vote aggregation."""

from __future__ import annotations

from collections.abc import Sequence

from tradingbot.aggregation.base import SignalAggregator, StrategyVote
from tradingbot.enums import Signal


class VotingAggregator(SignalAggregator):
    """Count BUY vs SELL votes (HOLD abstains); the side ahead by ``min_margin`` wins.

    A tie — or a margin smaller than ``min_margin`` — yields HOLD, so the bot stays flat unless
    there is a clear plurality. Weights are ignored (one strategy, one vote).
    """

    def __init__(self, min_margin: int = 1) -> None:
        if min_margin < 1:
            raise ValueError("min_margin must be >= 1")
        self._min_margin = min_margin

    def reconcile(self, votes: Sequence[StrategyVote]) -> Signal:
        buys = sum(1 for v in votes if v.signal is Signal.BUY)
        sells = sum(1 for v in votes if v.signal is Signal.SELL)
        if buys - sells >= self._min_margin:
            return Signal.BUY
        if sells - buys >= self._min_margin:
            return Signal.SELL
        return Signal.HOLD
