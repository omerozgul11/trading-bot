"""Momentum indicators: RSI, Stochastic oscillator."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from tradingbot.indicators._core import check_period, wilder_rma


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Relative Strength Index (Wilder smoothing). Ranges 0–100.

    Seeded canonically from the first ``period`` price changes, so the first non-NaN value lands at
    index ``period``. All-up (or flat) series → 100; all-down → 0.
    """
    check_period(period)
    delta = series.diff()
    # Drop the leading NaN change so Wilder's seed uses only real gains/losses (canonical seeding).
    gain = delta.clip(lower=0.0).iloc[1:]
    loss = (-delta).clip(lower=0.0).iloc[1:]

    avg_gain = wilder_rma(gain, period)
    avg_loss = wilder_rma(loss, period)

    rs = avg_gain / avg_loss
    out = 100.0 - 100.0 / (1.0 + rs)
    # avg_loss == 0 (no down moves) -> RSI 100 by convention; NaN warmup stays NaN.
    out = out.where(avg_loss != 0.0, 100.0)
    return out.reindex(series.index).astype("float64")


@dataclass(frozen=True)
class StochasticResult:
    k: pd.Series
    d: pd.Series


def stochastic(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    k_period: int = 14,
    d_period: int = 3,
) -> StochasticResult:
    """Stochastic oscillator. %K = 100*(C - LL)/(HH - LL); %D = SMA(%K, d_period)."""
    check_period(k_period, name="k_period")
    check_period(d_period, name="d_period")
    lowest = low.rolling(window=k_period).min()
    highest = high.rolling(window=k_period).max()
    span = (highest - lowest).replace(0.0, pd.NA)
    k = 100.0 * (close - lowest) / span
    d = k.rolling(window=d_period).mean()
    return StochasticResult(k=k.astype("float64"), d=d.astype("float64"))
