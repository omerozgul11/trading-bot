"""Core domain enums shared across layers (see 01-architecture.md §4).

Kept broker-agnostic: adapters map their SDK's vocabulary to/from these. ``StrEnum`` members
serialize as their lowercase string value, which is convenient for logging and persistence.
"""

from __future__ import annotations

from enum import StrEnum


class Mode(StrEnum):
    """Execution mode. Paper is the safe default; live is hard-gated (ADR-008)."""

    PAPER = "paper"
    LIVE = "live"


class Signal(StrEnum):
    """A strategy's directional intent before sizing/risk."""

    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"


class OrderSide(StrEnum):
    BUY = "buy"
    SELL = "sell"


class OrderType(StrEnum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"
    STOP_LIMIT = "stop_limit"


class TimeInForce(StrEnum):
    DAY = "day"
    GTC = "gtc"
    IOC = "ioc"
    FOK = "fok"
    OPG = "opg"
    CLS = "cls"


class OrderStatus(StrEnum):
    """Normalized lifecycle status. Adapters map vendor statuses onto these."""

    NEW = "new"
    ACCEPTED = "accepted"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELED = "canceled"
    REJECTED = "rejected"
    EXPIRED = "expired"
    PENDING = "pending"
    UNKNOWN = "unknown"


# Statuses in which an order can still change (used by risk/execution polling later).
OPEN_ORDER_STATUSES: frozenset[OrderStatus] = frozenset(
    {
        OrderStatus.NEW,
        OrderStatus.ACCEPTED,
        OrderStatus.PARTIALLY_FILLED,
        OrderStatus.PENDING,
    }
)
