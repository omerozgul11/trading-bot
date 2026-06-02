"""Signal aggregation layer (01-architecture.md §5).

Sits between the strategy engine and risk: several strategies each emit a BUY/SELL/HOLD, and a
``SignalAggregator`` reconciles them into one final decision (voting / weighted / priority) before
anything reaches the risk layer. This keeps multi-strategy arbitration in one tested place.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass

from tradingbot.enums import Signal

# Directional score for a signal; HOLD is neutral.
_SCORE: dict[Signal, int] = {Signal.BUY: 1, Signal.HOLD: 0, Signal.SELL: -1}


@dataclass(frozen=True)
class StrategyVote:
    """One strategy's output entering the aggregator.

    ``weight`` is used by weighted reconciliation; voting ignores it; priority uses ``strategy``.
    """

    strategy: str
    signal: Signal
    weight: float = 1.0

    def __post_init__(self) -> None:
        if self.weight < 0:
            raise ValueError("weight must be non-negative")


def signal_score(signal: Signal) -> int:
    """Map BUY/HOLD/SELL to +1/0/-1."""
    return _SCORE[signal]


class SignalAggregator(ABC):
    """Reconcile multiple strategy votes into a single signal."""

    @abstractmethod
    def reconcile(self, votes: Sequence[StrategyVote]) -> Signal:
        """Collapse ``votes`` into one BUY/SELL/HOLD. Empty input must return HOLD."""
