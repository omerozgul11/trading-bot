"""Phase 1 data-layer tests: Bar mapping, frame schema, Parquet cache, AlpacaData (fake client)."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

from tradingbot.config import Settings
from tradingbot.data import DataProvider, bars_to_frame
from tradingbot.data.alpaca_data import AlpacaData, map_bar
from tradingbot.data.base import Bar, BarTimeframe
from tradingbot.data.cache import ParquetBarCache
from tradingbot.enums import Mode


def _bar(ts: datetime, close: float = 100.0) -> Bar:
    return Bar(
        symbol="AAPL",
        timestamp=ts,
        open=close - 1,
        high=close + 1,
        low=close - 2,
        close=close,
        volume=1000.0,
        trade_count=42,
        vwap=close,
    )


def test_bars_to_frame_schema_and_empty() -> None:
    empty = bars_to_frame([])
    assert list(empty.columns) == ["open", "high", "low", "close", "volume", "trade_count", "vwap"]
    assert len(empty) == 0

    bars = [_bar(datetime(2026, 6, 1, tzinfo=UTC))]
    frame = bars_to_frame(bars)
    assert len(frame) == 1
    assert frame["close"].iloc[0] == 100.0


def test_map_bar_adds_utc_when_naive() -> None:
    raw = SimpleNamespace(
        timestamp=datetime(2026, 6, 1, 14, 30),  # naive
        open=10.0,
        high=11.0,
        low=9.5,
        close=10.5,
        volume=500.0,
        trade_count=7,
        vwap=10.4,
    )
    bar = map_bar("AAPL", raw)
    assert bar.symbol == "AAPL"
    assert bar.timestamp.tzinfo is UTC
    assert bar.close == 10.5


def test_parquet_cache_roundtrip_and_merge(tmp_path: Any) -> None:
    cache = ParquetBarCache(root=tmp_path / "cache")
    tf = BarTimeframe.DAY_1

    assert cache.load("AAPL", tf) == []

    day1 = _bar(datetime(2026, 6, 1, tzinfo=UTC), close=100)
    day2 = _bar(datetime(2026, 6, 2, tzinfo=UTC), close=101)
    cache.save("AAPL", tf, [day1, day2])

    loaded = cache.load("AAPL", tf)
    assert len(loaded) == 2
    assert loaded[0].close == 100.0 and loaded[1].close == 101.0

    # Overlapping save dedupes on timestamp (keep last) and stays sorted.
    day2_revised = _bar(datetime(2026, 6, 2, tzinfo=UTC), close=999)
    day3 = _bar(datetime(2026, 6, 3, tzinfo=UTC), close=102)
    cache.save("AAPL", tf, [day2_revised, day3])

    merged = cache.load("AAPL", tf)
    assert [b.close for b in merged] == [100.0, 999.0, 102.0]


# --- AlpacaData against a fake client ------------------------------------------------------


class _FakeBarSet:
    def __init__(self, bars: list[Any]) -> None:
        self.data = {"AAPL": bars}


class _FakeDataClient:
    def __init__(self, bars: list[Any]) -> None:
        self._bars = bars

    def get_stock_bars(self, request: Any) -> _FakeBarSet:
        return _FakeBarSet(self._bars)

    def get_stock_latest_bar(self, request: Any) -> dict[str, Any]:
        return {"AAPL": self._bars[-1]} if self._bars else {}


def _raw(ts: datetime, close: float) -> SimpleNamespace:
    return SimpleNamespace(
        timestamp=ts,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=10.0,
        trade_count=1,
        vwap=close,
    )


def _data(client: Any, cache: ParquetBarCache | None = None) -> AlpacaData:
    settings = Settings(_env_file=None, mode=Mode.PAPER)  # type: ignore[call-arg]
    return AlpacaData(settings, client=client, cache=cache)


def test_alpaca_data_implements_interface() -> None:
    assert isinstance(_data(_FakeDataClient([])), DataProvider)


def test_get_history_maps_and_caches(tmp_path: Any) -> None:
    raws = [
        _raw(datetime(2026, 6, 1, tzinfo=UTC), 100),
        _raw(datetime(2026, 6, 2, tzinfo=UTC), 101),
    ]
    cache = ParquetBarCache(root=tmp_path / "cache")
    provider = _data(_FakeDataClient(raws), cache=cache)

    bars = provider.get_history("AAPL", BarTimeframe.DAY_1, datetime(2026, 6, 1, tzinfo=UTC))
    assert [b.close for b in bars] == [100.0, 101.0]
    # The fetch persisted to cache.
    assert len(cache.load("AAPL", BarTimeframe.DAY_1)) == 2


def test_get_latest_bar() -> None:
    raws = [_raw(datetime(2026, 6, 2, tzinfo=UTC), 101)]
    bar = _data(_FakeDataClient(raws)).get_latest_bar("AAPL", BarTimeframe.DAY_1)
    assert bar is not None and bar.close == 101.0


def test_get_latest_bar_none_when_empty() -> None:
    assert _data(_FakeDataClient([])).get_latest_bar("AAPL", BarTimeframe.DAY_1) is None
