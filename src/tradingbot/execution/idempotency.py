"""Deterministic client order IDs (ADR-007).

A client_order_id derived from (strategy, symbol, bar timestamp, intent) is stable across retries
and replays, so the same logical order can never fire twice — the venue (and SimulatedBroker)
dedupe on it. Reused by the engine now and by the webhook bridge in Phase 7.
"""

from __future__ import annotations

import hashlib
from datetime import datetime


def make_client_order_id(strategy: str, symbol: str, bar_ts: datetime, intent: str) -> str:
    """Return a stable 32-char id for one (strategy, symbol, bar, intent) decision."""
    raw = f"{strategy}|{symbol}|{bar_ts.isoformat()}|{intent}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]
