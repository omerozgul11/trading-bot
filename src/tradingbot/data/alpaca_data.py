"""Alpaca market-data adapter (live/paper bars).

Only place Alpaca's data SDK is imported. Maps Alpaca bars to the vendor-neutral :class:`Bar`. An
optional :class:`~tradingbot.data.cache.ParquetBarCache` serves cached history first and persists
fetched bars. Mapping helpers are pure for testing without a live client.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from tradingbot.config import Settings
from tradingbot.data.base import Bar, BarTimeframe, DataProvider
from tradingbot.data.cache import ParquetBarCache
from tradingbot.logging import get_logger

if TYPE_CHECKING:
    from alpaca.data.historical import StockHistoricalDataClient

log = get_logger("tradingbot.data.alpaca")


def _alpaca_timeframe(timeframe: BarTimeframe) -> Any:
    """Map a :class:`BarTimeframe` to an Alpaca ``TimeFrame``."""
    from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

    mapping = {
        BarTimeframe.MIN_1: (1, TimeFrameUnit.Minute),
        BarTimeframe.MIN_5: (5, TimeFrameUnit.Minute),
        BarTimeframe.MIN_15: (15, TimeFrameUnit.Minute),
        BarTimeframe.MIN_30: (30, TimeFrameUnit.Minute),
        BarTimeframe.HOUR_1: (1, TimeFrameUnit.Hour),
        BarTimeframe.DAY_1: (1, TimeFrameUnit.Day),
    }
    amount, unit = mapping[timeframe]
    return TimeFrame(amount, unit)


def map_bar(symbol: str, raw: Any) -> Bar:
    """Map an Alpaca bar object to a :class:`Bar`."""
    ts: datetime = raw.timestamp
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=UTC)
    tc = getattr(raw, "trade_count", None)
    vwap = getattr(raw, "vwap", None)
    return Bar(
        symbol=symbol,
        timestamp=ts,
        open=float(raw.open),
        high=float(raw.high),
        low=float(raw.low),
        close=float(raw.close),
        volume=float(raw.volume),
        trade_count=int(tc) if tc is not None else None,
        vwap=float(vwap) if vwap is not None else None,
    )


class AlpacaData(DataProvider):
    """Historical + latest bars from Alpaca, with an optional Parquet cache."""

    def __init__(
        self,
        settings: Settings,
        client: StockHistoricalDataClient | None = None,
        cache: ParquetBarCache | None = None,
    ) -> None:
        self._settings = settings
        self._cache = cache
        if client is not None:
            self._client = client
        else:
            from alpaca.data.historical import StockHistoricalDataClient

            self._client = StockHistoricalDataClient(
                api_key=settings.alpaca_api_key,
                secret_key=settings.alpaca_api_secret,
            )

    def get_history(
        self,
        symbol: str,
        timeframe: BarTimeframe,
        start: datetime,
        end: datetime | None = None,
        limit: int | None = None,
    ) -> list[Bar]:
        from alpaca.data.requests import StockBarsRequest

        request = StockBarsRequest(
            symbol_or_symbols=symbol,
            timeframe=_alpaca_timeframe(timeframe),
            start=start,
            end=end,
            limit=limit,
        )
        barset = self._client.get_stock_bars(request)
        raw_bars = barset.data.get(symbol, []) if hasattr(barset, "data") else barset[symbol]
        bars = [map_bar(symbol, b) for b in raw_bars]
        if self._cache is not None and bars:
            self._cache.save(symbol, timeframe, bars)
        log.info("history_fetched", symbol=symbol, timeframe=timeframe.value, count=len(bars))
        return bars

    def get_latest_bar(self, symbol: str, timeframe: BarTimeframe) -> Bar | None:
        from alpaca.data.requests import StockLatestBarRequest

        request = StockLatestBarRequest(symbol_or_symbols=symbol)
        result = self._client.get_stock_latest_bar(request)
        raw = result.get(symbol) if hasattr(result, "get") else None
        if raw is None:
            return None
        return map_bar(symbol, raw)
