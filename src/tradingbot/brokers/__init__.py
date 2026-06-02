"""Broker abstraction layer (ADR-001).

``BrokerInterface`` is the single seam every execution path goes through. ``AlpacaBroker`` (paper/
live) and, later, ``SimulatedBroker`` (backtest) implement it; nothing above the broker layer
depends on a vendor SDK.
"""

from tradingbot.brokers.base import (
    Account,
    BrokerError,
    BrokerInterface,
    Order,
    OrderRequest,
    Position,
)

__all__ = [
    "Account",
    "BrokerError",
    "BrokerInterface",
    "Order",
    "OrderRequest",
    "Position",
]
