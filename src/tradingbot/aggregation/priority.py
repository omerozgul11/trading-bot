"""Priority-order aggregation."""

from __future__ import annotations

from collections.abc import Sequence

from tradingbot.aggregation.base import SignalAggregator, StrategyVote
from tradingbot.enums import Signal


class PriorityAggregator(SignalAggregator):
    """Return the signal of the highest-priority strategy that is not HOLD.

    ``order`` lists strategy names from highest to lowest priority. The first strategy in that order
    with a BUY or SELL wins; if all priority strategies HOLD (or none are present), the result is
    HOLD. Votes whose strategy name is not in ``order`` are ignored.
    """

    def __init__(self, order: Sequence[str]) -> None:
        if not order:
            raise ValueError("order must list at least one strategy name")
        if len(set(order)) != len(order):
            raise ValueError("order must not contain duplicate strategy names")
        self._order = list(order)

    def reconcile(self, votes: Sequence[StrategyVote]) -> Signal:
        by_name = {v.strategy: v.signal for v in votes}
        for name in self._order:
            signal = by_name.get(name, Signal.HOLD)
            if signal is not Signal.HOLD:
                return signal
        return Signal.HOLD
