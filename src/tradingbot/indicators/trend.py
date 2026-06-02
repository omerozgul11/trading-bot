"""Trend indicators: SMA, EMA, MACD, ADX."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from tradingbot.indicators._core import check_period, true_range, wilder_rma


def sma(series: pd.Series, period: int) -> pd.Series:
    """Simple moving average."""
    check_period(period)
    return series.rolling(window=period).mean()


def ema(series: pd.Series, period: int) -> pd.Series:
    """Exponential moving average (``adjust=False`` recursive form)."""
    check_period(period)
    return series.ewm(span=period, adjust=False).mean()


@dataclass(frozen=True)
class MACDResult:
    macd: pd.Series
    signal: pd.Series
    histogram: pd.Series


def macd(
    series: pd.Series,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
) -> MACDResult:
    """Moving Average Convergence Divergence."""
    if fast_period >= slow_period:
        raise ValueError("fast_period must be < slow_period")
    macd_line = ema(series, fast_period) - ema(series, slow_period)
    signal_line = ema(macd_line, signal_period)
    return MACDResult(macd=macd_line, signal=signal_line, histogram=macd_line - signal_line)


@dataclass(frozen=True)
class ADXResult:
    adx: pd.Series
    plus_di: pd.Series
    minus_di: pd.Series


def adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> ADXResult:
    """Average Directional Index with +DI / -DI (Wilder)."""
    check_period(period)
    up_move = high.diff()
    down_move = -low.diff()

    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)

    atr = wilder_rma(true_range(high, low, close), period)
    plus_di = 100.0 * wilder_rma(plus_dm, period) / atr
    minus_di = 100.0 * wilder_rma(minus_dm, period) / atr

    di_sum = (plus_di + minus_di).replace(0.0, pd.NA)
    dx = 100.0 * (plus_di - minus_di).abs() / di_sum
    adx_line = wilder_rma(dx.astype("float64"), period)
    return ADXResult(adx=adx_line, plus_di=plus_di, minus_di=minus_di)
