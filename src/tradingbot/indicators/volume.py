"""Volume indicators: VWAP."""

from __future__ import annotations

import pandas as pd


def vwap(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    volume: pd.Series,
) -> pd.Series:
    """Volume-Weighted Average Price (running, over the provided window).

    Uses the typical price ``(H + L + C) / 3``. This is a *cumulative* VWAP over whatever series is
    passed in — anchor it to a session by slicing the bars to that session before calling.
    """
    typical = (high + low + close) / 3.0
    cum_pv = (typical * volume).cumsum()
    cum_vol = volume.cumsum().replace(0.0, pd.NA)
    return (cum_pv / cum_vol).astype("float64")
