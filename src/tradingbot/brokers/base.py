"""Broker interface + broker-agnostic domain types (01-architecture.md §5).

Money and quantities use :class:`decimal.Decimal` to avoid float drift in account/P&L math. Bars
(OHLCV that feed indicators) use floats and live in the data layer, not here.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from tradingbot.enums import OrderSide, OrderStatus, OrderType, TimeInForce


class BrokerError(RuntimeError):
    """Raised when a broker operation fails (network, auth, rejected request)."""


@dataclass(frozen=True, slots=True)
class OrderRequest:
    """An order to submit. Exactly one of ``qty`` or ``notional`` must be set.

    ``client_order_id`` is the idempotency key (ADR-007): the same id submitted twice must not
    create two orders. Adapters pass it through to the venue, which dedupes on it.
    """

    symbol: str
    side: OrderSide
    qty: Decimal | None = None
    notional: Decimal | None = None
    type: OrderType = OrderType.MARKET
    time_in_force: TimeInForce = TimeInForce.DAY
    limit_price: Decimal | None = None
    stop_price: Decimal | None = None
    client_order_id: str | None = None

    def __post_init__(self) -> None:
        if (self.qty is None) == (self.notional is None):
            raise ValueError("exactly one of qty or notional must be set")
        if self.qty is not None and self.qty <= 0:
            raise ValueError("qty must be positive")
        if self.notional is not None and self.notional <= 0:
            raise ValueError("notional must be positive")
        if self.type in (OrderType.LIMIT, OrderType.STOP_LIMIT) and self.limit_price is None:
            raise ValueError(f"{self.type} order requires limit_price")
        if self.type in (OrderType.STOP, OrderType.STOP_LIMIT) and self.stop_price is None:
            raise ValueError(f"{self.type} order requires stop_price")
        if self.notional is not None and self.type is not OrderType.MARKET:
            raise ValueError("notional orders are only supported for market orders")


@dataclass(frozen=True, slots=True)
class Order:
    """A submitted order's current state, normalized across brokers."""

    id: str
    symbol: str
    side: OrderSide
    type: OrderType
    status: OrderStatus
    qty: Decimal | None
    filled_qty: Decimal
    client_order_id: str | None = None
    filled_avg_price: Decimal | None = None
    submitted_at: datetime | None = None
    limit_price: Decimal | None = None
    stop_price: Decimal | None = None

    @property
    def is_open(self) -> bool:
        from tradingbot.enums import OPEN_ORDER_STATUSES

        return self.status in OPEN_ORDER_STATUSES


@dataclass(frozen=True, slots=True)
class Position:
    """An open position, normalized across brokers. ``qty`` is signed (negative = short)."""

    symbol: str
    qty: Decimal
    avg_entry_price: Decimal
    market_value: Decimal
    unrealized_pl: Decimal
    current_price: Decimal | None = None

    @property
    def is_long(self) -> bool:
        return self.qty > 0

    @property
    def is_short(self) -> bool:
        return self.qty < 0


@dataclass(frozen=True, slots=True)
class Account:
    """Account snapshot used by the risk layer for sizing and limit checks."""

    account_number: str
    equity: Decimal
    cash: Decimal
    buying_power: Decimal
    currency: str = "USD"
    pattern_day_trader: bool = False
    trading_blocked: bool = False


class BrokerInterface(ABC):
    """The single contract for order execution and account/position reads.

    Implementations: :class:`~tradingbot.brokers.alpaca.AlpacaBroker` (paper/live) and, in Phase 4,
    ``SimulatedBroker`` (backtest). Methods raise :class:`BrokerError` on failure.
    """

    @abstractmethod
    def get_account(self) -> Account:
        """Return the current account snapshot."""

    @abstractmethod
    def get_positions(self) -> list[Position]:
        """Return all open positions."""

    @abstractmethod
    def get_position(self, symbol: str) -> Position | None:
        """Return the open position for ``symbol``, or None if flat."""

    @abstractmethod
    def submit_order(self, request: OrderRequest) -> Order:
        """Submit an order and return its accepted state. Idempotent on ``client_order_id``."""

    @abstractmethod
    def get_order(self, order_id: str) -> Order:
        """Fetch an order by the broker's order id."""

    @abstractmethod
    def get_order_by_client_id(self, client_order_id: str) -> Order | None:
        """Fetch an order by its client_order_id, or None if not found (idempotency check)."""

    @abstractmethod
    def cancel_order(self, order_id: str) -> None:
        """Cancel an open order by id."""
