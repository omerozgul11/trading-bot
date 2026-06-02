"""Signal aggregation (01-architecture.md §5): reconcile many strategies into one decision.

Three reconciliation modes behind one ``SignalAggregator`` interface: :class:`VotingAggregator`
(majority), :class:`WeightedAggregator` (weighted score), :class:`PriorityAggregator` (priority
order). All feed the risk layer next — aggregation never bypasses Risk.
"""

from tradingbot.aggregation.base import SignalAggregator, StrategyVote, signal_score
from tradingbot.aggregation.priority import PriorityAggregator
from tradingbot.aggregation.voting import VotingAggregator
from tradingbot.aggregation.weighted import WeightedAggregator

__all__ = [
    "PriorityAggregator",
    "SignalAggregator",
    "StrategyVote",
    "VotingAggregator",
    "WeightedAggregator",
    "signal_score",
]
