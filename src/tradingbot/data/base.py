"""DataProvider interface + the ``Bar`` type (01-architecture.md §5).

Bars carry OHLCV as floats — they feed numeric indicator functions (Phase 2). The interface returns
plain ``list[Bar]`` to stay vendor- and pandas-agnostic; :func:`bars_to_frame` converts to a
timestamp-indexed DataFrame when a strategy wants one.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd


class BarTimeframe(StrEnum):
    """Supported bar timeframes (vendor-neutral; adapters map to their SDK)."""

    MIN_1 = "1Min"
    MIN_5 = "5Min"
    MIN_15 = "15Min"
    MIN_30 = "30Min"
    HOUR_1 = "1Hour"
    DAY_1 = "1Day"


@dataclass(frozen=True, slots=True)
class Bar:
    """A single OHLCV bar for one symbol at one timestamp (timezone-aware, UTC)."""

    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    trade_count: int | None = None
    vwap: float | None = None


class DataProvider(ABC):
    """Historical + live bar access. Same interface for backtest and live (parity)."""

    @abstractmethod
    def get_history(
        self,
        symbol: str,
        timeframe: BarTimeframe,
        start: datetime,
        end: datetime | None = None,
        limit: int | None = None,
    ) -> list[Bar]:
        """Return bars for ``symbol`` in ``[start, end]`` ordered oldest→newest."""

    @abstractmethod
    def get_latest_bar(self, symbol: str, timeframe: BarTimeframe) -> Bar | None:
        """Return the most recent completed bar for ``symbol``, or None if unavailable."""


def bars_to_frame(bars: list[Bar]) -> pd.DataFrame:
    """Convert bars to a UTC ``DatetimeIndex`` DataFrame with OHLCV columns.

    Empty input yields an empty frame with the expected columns so downstream code can rely on the
    schema without special-casing.
    """
    import pandas as pd

    columns = ["open", "high", "low", "close", "volume", "trade_count", "vwap"]
    if not bars:
        empty = pd.DataFrame(columns=columns)
        empty.index = pd.DatetimeIndex([], tz="UTC", name="timestamp")
        return empty

    index = pd.DatetimeIndex([b.timestamp for b in bars], name="timestamp")
    data = {
        "open": [b.open for b in bars],
        "high": [b.high for b in bars],
        "low": [b.low for b in bars],
        "close": [b.close for b in bars],
        "volume": [b.volume for b in bars],
        "trade_count": [b.trade_count for b in bars],
        "vwap": [b.vwap for b in bars],
    }
    return pd.DataFrame(data, index=index)
