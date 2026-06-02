"""In-memory historical data provider for backtests.

Implements the same :class:`DataProvider` interface as ``AlpacaData``, so the engine's data access
is identical in backtest and live. Bars are preloaded (e.g. from the Parquet cache or a CSV) and
served by time range.
"""

from __future__ import annotations

from datetime import datetime

from tradingbot.data.base import Bar, BarTimeframe, DataProvider


class HistoricalDataProvider(DataProvider):
    """Serves preloaded bars for one or more symbols (single timeframe per store)."""

    def __init__(self, bars_by_symbol: dict[str, list[Bar]]) -> None:
        # Store sorted oldest -> newest.
        self._bars = {
            sym: sorted(bars, key=lambda b: b.timestamp) for sym, bars in bars_by_symbol.items()
        }

    def get_history(
        self,
        symbol: str,
        timeframe: BarTimeframe,
        start: datetime,
        end: datetime | None = None,
        limit: int | None = None,
    ) -> list[Bar]:
        bars = [
            b
            for b in self._bars.get(symbol, [])
            if b.timestamp >= start and (end is None or b.timestamp <= end)
        ]
        if limit is not None:
            bars = bars[-limit:]
        return bars

    def get_latest_bar(self, symbol: str, timeframe: BarTimeframe) -> Bar | None:
        bars = self._bars.get(symbol)
        return bars[-1] if bars else None
