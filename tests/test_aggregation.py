"""Phase 3 aggregation tests: voting, weighted, and priority reconciliation."""

from __future__ import annotations

import pytest

from tradingbot.aggregation import (
    PriorityAggregator,
    StrategyVote,
    VotingAggregator,
    WeightedAggregator,
)
from tradingbot.enums import Signal


def vote(name: str, signal: Signal, weight: float = 1.0) -> StrategyVote:
    return StrategyVote(strategy=name, signal=signal, weight=weight)


# --- shared ---------------------------------------------------------------------------------


def test_empty_votes_hold() -> None:
    assert VotingAggregator().reconcile([]) is Signal.HOLD
    assert WeightedAggregator().reconcile([]) is Signal.HOLD
    assert PriorityAggregator(["a"]).reconcile([]) is Signal.HOLD


def test_strategy_vote_rejects_negative_weight() -> None:
    with pytest.raises(ValueError):
        StrategyVote(strategy="a", signal=Signal.BUY, weight=-1.0)


# --- voting ---------------------------------------------------------------------------------


def test_voting_majority_and_tie() -> None:
    agg = VotingAggregator()
    two_buys = [vote("a", Signal.BUY), vote("b", Signal.BUY), vote("c", Signal.SELL)]
    two_sells = [vote("a", Signal.SELL), vote("b", Signal.SELL), vote("c", Signal.BUY)]
    assert agg.reconcile(two_buys) is Signal.BUY
    assert agg.reconcile(two_sells) is Signal.SELL
    assert agg.reconcile([vote("a", Signal.BUY), vote("b", Signal.SELL)]) is Signal.HOLD


def test_voting_holds_abstain() -> None:
    agg = VotingAggregator()
    votes = [vote("a", Signal.BUY), vote("b", Signal.HOLD), vote("c", Signal.HOLD)]
    assert agg.reconcile(votes) is Signal.BUY


def test_voting_min_margin() -> None:
    agg = VotingAggregator(min_margin=2)
    votes = [vote("a", Signal.BUY), vote("b", Signal.BUY), vote("c", Signal.SELL)]
    assert agg.reconcile(votes) is Signal.HOLD  # margin 1 < 2
    votes.append(vote("d", Signal.BUY))
    assert agg.reconcile(votes) is Signal.BUY  # margin 2


def test_voting_validation() -> None:
    with pytest.raises(ValueError):
        VotingAggregator(min_margin=0)


# --- weighted -------------------------------------------------------------------------------


def test_weighted_threshold() -> None:
    agg = WeightedAggregator(buy_threshold=0.5, sell_threshold=-0.5)
    # (2*+1 + 1*-1)/3 = 0.333 -> inside band -> HOLD
    assert agg.reconcile([vote("a", Signal.BUY, 2), vote("b", Signal.SELL, 1)]) is Signal.HOLD
    # (3*+1 + 1*-1)/4 = 0.5 -> BUY
    assert agg.reconcile([vote("a", Signal.BUY, 3), vote("b", Signal.SELL, 1)]) is Signal.BUY
    # (3*-1 + 1*+1)/4 = -0.5 -> SELL
    assert agg.reconcile([vote("a", Signal.SELL, 3), vote("b", Signal.BUY, 1)]) is Signal.SELL


def test_weighted_zero_weight_holds() -> None:
    assert WeightedAggregator().reconcile([vote("a", Signal.BUY, 0.0)]) is Signal.HOLD


def test_weighted_validation() -> None:
    with pytest.raises(ValueError):
        WeightedAggregator(buy_threshold=0.3, sell_threshold=0.5)


# --- priority -------------------------------------------------------------------------------


def test_priority_picks_first_non_hold() -> None:
    agg = PriorityAggregator(["a", "b", "c"])
    votes = [vote("a", Signal.HOLD), vote("b", Signal.SELL), vote("c", Signal.BUY)]
    assert agg.reconcile(votes) is Signal.SELL


def test_priority_top_wins() -> None:
    agg = PriorityAggregator(["a", "b"])
    assert agg.reconcile([vote("a", Signal.BUY), vote("b", Signal.SELL)]) is Signal.BUY


def test_priority_ignores_unknown_and_all_hold() -> None:
    agg = PriorityAggregator(["a", "b"])
    assert agg.reconcile([vote("z", Signal.BUY)]) is Signal.HOLD
    assert agg.reconcile([vote("a", Signal.HOLD), vote("b", Signal.HOLD)]) is Signal.HOLD


def test_priority_validation() -> None:
    with pytest.raises(ValueError):
        PriorityAggregator([])
    with pytest.raises(ValueError):
        PriorityAggregator(["a", "a"])
