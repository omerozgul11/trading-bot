"""Strategy engine (01-architecture.md §5).

``Strategy`` is the single interface every strategy type implements. Phase 2 ships single-indicator
strategies; Phase 3 adds composite/multi-factor strategies and the aggregation layer behind the
same interface.
"""

from tradingbot.strategies.base import (
    Strategy,
    StrategyContext,
    crossed_above,
    crossed_below,
)
from tradingbot.strategies.single import MovingAverageCrossover, RsiThreshold

__all__ = [
    "MovingAverageCrossover",
    "RsiThreshold",
    "Strategy",
    "StrategyContext",
    "crossed_above",
    "crossed_below",
]
