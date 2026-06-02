"""Indicator library (ADR-003): pure functions shared by all strategy types.

Single-indicator AND composite strategies import these — indicators are never reimplemented inside a
strategy. Organized by family: :mod:`trend`, :mod:`momentum`, :mod:`volatility`, :mod:`volume`.
"""

from tradingbot.indicators.momentum import (
    StochasticResult,
    rsi,
    stochastic,
)
from tradingbot.indicators.trend import (
    ADXResult,
    MACDResult,
    adx,
    ema,
    macd,
    sma,
)
from tradingbot.indicators.volatility import (
    BollingerResult,
    atr,
    bollinger_bands,
)
from tradingbot.indicators.volume import vwap

__all__ = [
    "ADXResult",
    "BollingerResult",
    "MACDResult",
    "StochasticResult",
    "adx",
    "atr",
    "bollinger_bands",
    "ema",
    "macd",
    "rsi",
    "sma",
    "stochastic",
    "vwap",
]
