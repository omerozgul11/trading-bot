"""On-disk bar cache (Parquet) under ``data/`` (gitignored).

Avoids re-downloading history during repeated backtests/param sweeps. Keyed by symbol+timeframe;
``save`` merges with whatever is already cached and dedupes on timestamp, so partial overlapping
fetches converge to one clean, sorted series.
"""

from __future__ import annotations

from datetime import UTC
from pathlib import Path

import pandas as pd

from tradingbot.data.base import Bar, BarTimeframe

_COLUMNS = ["timestamp", "open", "high", "low", "close", "volume", "trade_count", "vwap"]


def _bars_to_frame(bars: list[Bar]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "timestamp": [b.timestamp for b in bars],
            "open": [b.open for b in bars],
            "high": [b.high for b in bars],
            "low": [b.low for b in bars],
            "close": [b.close for b in bars],
            "volume": [b.volume for b in bars],
            "trade_count": [b.trade_count for b in bars],
            "vwap": [b.vwap for b in bars],
        },
        columns=_COLUMNS,
    )


def _frame_to_bars(df: pd.DataFrame, symbol: str) -> list[Bar]:
    bars: list[Bar] = []
    for row in df.itertuples(index=False):
        ts = pd.Timestamp(row.timestamp).to_pydatetime()
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        tc = row.trade_count
        vwap = row.vwap
        bars.append(
            Bar(
                symbol=symbol,
                timestamp=ts,
                open=float(row.open),
                high=float(row.high),
                low=float(row.low),
                close=float(row.close),
                volume=float(row.volume),
                trade_count=None if pd.isna(tc) else int(tc),
                vwap=None if pd.isna(vwap) else float(vwap),
            )
        )
    return bars


class ParquetBarCache:
    """File-backed cache of OHLCV bars, one Parquet file per symbol+timeframe."""

    def __init__(self, root: Path | str = Path("data/cache")) -> None:
        self._root = Path(root)

    def _path(self, symbol: str, timeframe: BarTimeframe) -> Path:
        return self._root / f"{symbol.upper()}_{timeframe.value}.parquet"

    def load(self, symbol: str, timeframe: BarTimeframe) -> list[Bar]:
        """Return all cached bars for symbol+timeframe (oldest→newest), or [] if none."""
        path = self._path(symbol, timeframe)
        if not path.exists():
            return []
        df = pd.read_parquet(path)
        return _frame_to_bars(df, symbol.upper())

    def save(self, symbol: str, timeframe: BarTimeframe, bars: list[Bar]) -> None:
        """Merge ``bars`` into the cache, deduping on timestamp and keeping it sorted."""
        if not bars:
            return
        self._root.mkdir(parents=True, exist_ok=True)
        path = self._path(symbol, timeframe)

        new_df = _bars_to_frame(bars)
        if path.exists():
            existing = pd.read_parquet(path)
            combined = pd.concat([existing, new_df], ignore_index=True)
        else:
            combined = new_df

        combined = (
            combined.drop_duplicates(subset="timestamp", keep="last")
            .sort_values("timestamp")
            .reset_index(drop=True)
        )
        combined.to_parquet(path, index=False)
