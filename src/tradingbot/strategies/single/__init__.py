"""Single-indicator strategies (Phase 2): one indicator, one decision, common interface."""

from tradingbot.strategies.single.ma_crossover import MovingAverageCrossover
from tradingbot.strategies.single.rsi_threshold import RsiThreshold

__all__ = ["MovingAverageCrossover", "RsiThreshold"]
