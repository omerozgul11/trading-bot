"""Volatility indicators: Bollinger Bands, ATR."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from tradingbot.indicators._core import check_period, true_range, wilder_rma
from tradingbot.indicators.trend import sma


@dataclass(frozen=True)
class BollingerResult:
    upper: pd.Series
    middle: pd.Series
    lower: pd.Series


def bollinger_bands(
    series: pd.Series,
    period: int = 20,
    num_std: float = 2.0,
) -> BollingerResult:
    """Bollinger Bands around an SMA, using population std (ddof=0)."""
    check_period(period)
    if num_std <= 0:
        raise ValueError("num_std must be positive")
    middle = sma(series, period)
    std = series.rolling(window=period).std(ddof=0)
    return BollingerResult(
        upper=middle + num_std * std,
        middle=middle,
        lower=middle - num_std * std,
    )


def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    """Average True Range (Wilder smoothing of true range)."""
    check_period(period)
    return wilder_rma(true_range(high, low, close), period)
