"""Composite / multi-factor strategies (Phase 3).

A single Strategy that combines several indicators into one decision — via rule-based confluence
(:class:`ConfluenceStrategy`) or a weighted scoring model (:class:`WeightedScoreStrategy`). Built
from reusable :mod:`factors`. Same ``Strategy`` interface as single strategies.
"""

from tradingbot.strategies.composite.confluence import ConfluenceStrategy
from tradingbot.strategies.composite.factors import (
    Factor,
    MacdFactor,
    RsiFactor,
    TrendFactor,
    VwapFactor,
)
from tradingbot.strategies.composite.weighted_score import WeightedScoreStrategy

__all__ = [
    "ConfluenceStrategy",
    "Factor",
    "MacdFactor",
    "RsiFactor",
    "TrendFactor",
    "VwapFactor",
    "WeightedScoreStrategy",
]
