"""Phase 2 indicator tests: exact hand-computed values + property/boundary checks (ADR-003)."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from tradingbot.indicators import (
    adx,
    atr,
    bollinger_bands,
    ema,
    macd,
    rsi,
    sma,
    stochastic,
    vwap,
)


def s(values: list[float]) -> pd.Series:
    return pd.Series(values, dtype="float64")


# --- SMA / EMA: exact -----------------------------------------------------------------------


def test_sma_exact() -> None:
    out = sma(s([1, 2, 3, 4, 5]), 3)
    assert math.isnan(out.iloc[1])
    assert out.iloc[2] == pytest.approx(2.0)
    assert out.iloc[4] == pytest.approx(4.0)


def test_ema_exact_adjust_false() -> None:
    # alpha = 2/(3+1) = 0.5; recursive from the first value.
    out = ema(s([1, 2, 3, 4, 5]), 3)
    assert out.iloc[0] == pytest.approx(1.0)
    assert out.iloc[2] == pytest.approx(2.25)
    assert out.iloc[4] == pytest.approx(4.0625)


def test_period_validation() -> None:
    with pytest.raises(ValueError):
        sma(s([1, 2, 3]), 0)
    with pytest.raises(ValueError):
        ema(s([1, 2, 3]), -1)


# --- MACD -----------------------------------------------------------------------------------


def test_macd_constant_series_is_zero() -> None:
    out = macd(s([5.0] * 40))
    assert out.macd.iloc[-1] == pytest.approx(0.0)
    assert out.signal.iloc[-1] == pytest.approx(0.0)
    assert out.histogram.iloc[-1] == pytest.approx(0.0)


def test_macd_rejects_bad_periods() -> None:
    with pytest.raises(ValueError):
        macd(s([1.0] * 30), fast_period=26, slow_period=12)


# --- Bollinger ------------------------------------------------------------------------------


def test_bollinger_population_std() -> None:
    out = bollinger_bands(s([1, 2, 3, 4, 5]), period=3, num_std=2.0)
    # Window [1,2,3]: mean 2, population std sqrt(2/3).
    expected_std = math.sqrt(2.0 / 3.0)
    assert out.middle.iloc[2] == pytest.approx(2.0)
    assert out.upper.iloc[2] == pytest.approx(2.0 + 2.0 * expected_std)
    assert out.lower.iloc[2] == pytest.approx(2.0 - 2.0 * expected_std)


# --- VWAP -----------------------------------------------------------------------------------


def test_vwap_cumulative_and_volume_weighted() -> None:
    high = low = close = s([10, 20, 30])
    out = vwap(high, low, close, s([1, 1, 1]))
    assert list(out.round(6)) == [10.0, 15.0, 20.0]

    weighted = vwap(s([10, 20]), s([10, 20]), s([10, 20]), s([1, 3]))
    assert weighted.iloc[1] == pytest.approx(17.5)  # (10*1 + 20*3) / 4


# --- RSI ------------------------------------------------------------------------------------


def _ref_rsi(prices: list[float], period: int) -> list[float]:
    """Independent pure-Python Wilder RSI to cross-check the pandas implementation."""
    deltas = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    gains = [max(d, 0.0) for d in deltas]
    losses = [max(-d, 0.0) for d in deltas]
    out = [math.nan] * len(prices)
    if len(deltas) < period:
        return out

    def rsi_val(ag: float, al: float) -> float:
        if al == 0.0:
            return 100.0
        return 100.0 - 100.0 / (1.0 + ag / al)

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    out[period] = rsi_val(avg_gain, avg_loss)
    for i in range(period + 1, len(prices)):
        avg_gain = (avg_gain * (period - 1) + gains[i - 1]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i - 1]) / period
        out[i] = rsi_val(avg_gain, avg_loss)
    return out


def test_rsi_matches_reference() -> None:
    prices = [
        44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08,
        45.89, 46.03, 45.61, 46.28, 46.28, 46.00, 46.03, 46.41, 46.22, 45.64,
    ]
    got = rsi(s(prices), 14)
    ref = _ref_rsi(prices, 14)
    for i in range(len(prices)):
        if math.isnan(ref[i]):
            assert math.isnan(got.iloc[i])
        else:
            assert got.iloc[i] == pytest.approx(ref[i], abs=1e-9)
    # Sanity: first valid value lands at index `period` and is the classic ~70.5.
    assert got.iloc[14] == pytest.approx(70.53, abs=0.1)


def test_rsi_extremes() -> None:
    assert rsi(s([float(i) for i in range(1, 30)]), 14).iloc[-1] == pytest.approx(100.0)
    assert rsi(s([float(i) for i in range(30, 1, -1)]), 14).iloc[-1] == pytest.approx(0.0)


# --- Stochastic -----------------------------------------------------------------------------


def test_stochastic_at_top_of_range_is_100() -> None:
    closes = [float(i) for i in range(1, 21)]
    high = s(closes)
    low = s([c - 1 for c in closes])
    out = stochastic(high, low, s(closes), k_period=14, d_period=3)
    assert out.k.iloc[-1] == pytest.approx(100.0)


def test_stochastic_at_bottom_of_range_is_0() -> None:
    closes = [float(i) for i in range(20, 0, -1)]
    high = s([c + 1 for c in closes])
    low = s(closes)
    out = stochastic(s([c + 1 for c in closes]), low, s(closes), k_period=14, d_period=3)
    assert out.k.iloc[-1] == pytest.approx(0.0)
    _ = high  # documents the constructed range


# --- ATR / ADX ------------------------------------------------------------------------------


def test_atr_constant_true_range() -> None:
    n = 30
    high = s([11.0] * n)
    low = s([10.0] * n)
    close = s([10.5] * n)
    out = atr(high, low, close, 14)
    assert out.iloc[-1] == pytest.approx(1.0)


def test_adx_strong_uptrend() -> None:
    closes = [float(i) for i in range(1, 51)]
    series = s(closes)
    out = adx(series, series, series, period=14)
    assert out.plus_di.iloc[-1] > out.minus_di.iloc[-1]
    assert out.adx.iloc[-1] == pytest.approx(100.0, abs=1.0)
    # Bounds hold everywhere they're defined.
    defined = out.adx.dropna().to_numpy()
    assert np.all((defined >= 0.0) & (defined <= 100.0 + 1e-9))
