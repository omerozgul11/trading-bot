"""Data layer (01-architecture.md §5).

One ``DataProvider`` interface serves both historical (backtest) and live bars, so the engine code
path is identical in both. ``AlpacaData`` implements it for live/paper; a cached/historical provider
backs the backtest. ``ParquetBarCache`` persists fetched bars to ``data/`` (gitignored).
"""

from tradingbot.data.base import Bar, BarTimeframe, DataProvider, bars_to_frame

__all__ = ["Bar", "BarTimeframe", "DataProvider", "bars_to_frame"]
