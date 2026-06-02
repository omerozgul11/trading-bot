"""Shared internals for the indicator library (ADR-003: hand-rolled, no TA-Lib).

Indicators are pure functions over ``pandas.Series``. Keeping the math here (Wilder smoothing,
validation, true range) means every indicator and strategy shares one tested implementation.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def check_period(period: int, *, name: str = "period") -> None:
    if period < 1:
        raise ValueError(f"{name} must be >= 1, got {period}")


def wilder_rma(values: pd.Series, period: int) -> pd.Series:
    """Wilder's running moving average (a.k.a. RMA / SMMA).

    Seeded with the simple mean of the first ``period`` values, then smoothed recursively:
    ``rma_t = (rma_{t-1} * (period - 1) + value_t) / period``. This is the canonical smoothing
    behind RSI, ATR, and ADX. The first ``period - 1`` outputs are NaN.
    """
    check_period(period)
    arr = values.to_numpy(dtype="float64")
    out = np.full(arr.shape, np.nan, dtype="float64")
    n = arr.shape[0]

    # Seed from the first non-NaN value so leading NaNs (e.g. the DX series feeding ADX) don't
    # poison the average. NaNs are expected only as a leading prefix in our usage.
    valid = np.flatnonzero(~np.isnan(arr))
    if valid.size < period:
        return pd.Series(out, index=values.index)
    start = int(valid[0])
    seed_slice = arr[start : start + period]
    if start + period > n or np.isnan(seed_slice).any():
        return pd.Series(out, index=values.index)

    prev = float(seed_slice.mean())
    out[start + period - 1] = prev
    for i in range(start + period, n):
        prev = (prev * (period - 1) + arr[i]) / period
        out[i] = prev
    return pd.Series(out, index=values.index)


def true_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    """True range: max(H-L, |H-prevC|, |L-prevC|). First bar uses H-L (no prior close)."""
    prev_close = close.shift(1)
    hl = high - low
    hc = (high - prev_close).abs()
    lc = (low - prev_close).abs()
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    tr.iloc[0] = float(high.iloc[0] - low.iloc[0])
    return tr
