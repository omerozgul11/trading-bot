"""Execution layer: the one engine loop, sizing, metrics, and idempotency (Phase 4+)."""

from tradingbot.execution.engine import BacktestResult, Decision, Engine
from tradingbot.execution.idempotency import make_client_order_id
from tradingbot.execution.metrics import Metrics, compute_metrics
from tradingbot.execution.sizing import FixedFractionSizing, SizingPolicy

__all__ = [
    "BacktestResult",
    "Decision",
    "Engine",
    "FixedFractionSizing",
    "Metrics",
    "SizingPolicy",
    "compute_metrics",
    "make_client_order_id",
]
