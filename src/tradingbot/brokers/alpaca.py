"""Alpaca broker adapter (ADR-001), paper or live by base-URL/key set.

This module is the only place Alpaca's trading SDK is imported. It maps Alpaca's vocabulary onto the
broker-agnostic domain types in :mod:`tradingbot.brokers.base`. Mapping helpers are module-level and
pure so they can be unit-tested without a live client (tests inject a fake client).
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Any

from tradingbot.brokers.base import (
    Account,
    BrokerError,
    BrokerInterface,
    Order,
    OrderRequest,
    Position,
)
from tradingbot.config import Settings
from tradingbot.enums import OrderSide, OrderStatus, OrderType
from tradingbot.logging import get_logger

if TYPE_CHECKING:
    from alpaca.trading.client import TradingClient

log = get_logger("tradingbot.brokers.alpaca")

# Alpaca order status (string) -> normalized OrderStatus.
_STATUS_MAP: dict[str, OrderStatus] = {
    "new": OrderStatus.NEW,
    "accepted": OrderStatus.ACCEPTED,
    "pending_new": OrderStatus.PENDING,
    "accepted_for_bidding": OrderStatus.ACCEPTED,
    "partially_filled": OrderStatus.PARTIALLY_FILLED,
    "filled": OrderStatus.FILLED,
    "done_for_day": OrderStatus.ACCEPTED,
    "canceled": OrderStatus.CANCELED,
    "pending_cancel": OrderStatus.PENDING,
    "expired": OrderStatus.EXPIRED,
    "replaced": OrderStatus.CANCELED,
    "pending_replace": OrderStatus.PENDING,
    "rejected": OrderStatus.REJECTED,
    "suspended": OrderStatus.PENDING,
    "calculated": OrderStatus.PENDING,
    "stopped": OrderStatus.PENDING,
    "held": OrderStatus.PENDING,
}


def _dec(value: Any) -> Decimal | None:
    """Coerce an Alpaca numeric (often a string) to Decimal, or None."""
    if value is None or value == "":
        return None
    return Decimal(str(value))


def _enum_value(value: Any) -> str:
    """Return the lowercase string value of an Alpaca enum or raw string."""
    raw = getattr(value, "value", value)
    return str(raw).lower()


def map_account(raw: Any) -> Account:
    return Account(
        account_number=str(raw.account_number),
        equity=_dec(raw.equity) or Decimal(0),
        cash=_dec(raw.cash) or Decimal(0),
        buying_power=_dec(raw.buying_power) or Decimal(0),
        currency=str(getattr(raw, "currency", "USD") or "USD"),
        pattern_day_trader=bool(getattr(raw, "pattern_day_trader", False)),
        trading_blocked=bool(getattr(raw, "trading_blocked", False)),
    )


def map_position(raw: Any) -> Position:
    return Position(
        symbol=str(raw.symbol),
        qty=_dec(raw.qty) or Decimal(0),
        avg_entry_price=_dec(raw.avg_entry_price) or Decimal(0),
        market_value=_dec(raw.market_value) or Decimal(0),
        unrealized_pl=_dec(getattr(raw, "unrealized_pl", None)) or Decimal(0),
        current_price=_dec(getattr(raw, "current_price", None)),
    )


def map_order(raw: Any) -> Order:
    status = _STATUS_MAP.get(_enum_value(raw.status), OrderStatus.UNKNOWN)
    return Order(
        id=str(raw.id),
        symbol=str(raw.symbol),
        side=OrderSide(_enum_value(raw.side)),
        type=OrderType(_enum_value(getattr(raw, "order_type", None) or raw.type)),
        status=status,
        qty=_dec(raw.qty),
        filled_qty=_dec(raw.filled_qty) or Decimal(0),
        client_order_id=str(raw.client_order_id) if raw.client_order_id else None,
        filled_avg_price=_dec(getattr(raw, "filled_avg_price", None)),
        submitted_at=getattr(raw, "submitted_at", None),
        limit_price=_dec(getattr(raw, "limit_price", None)),
        stop_price=_dec(getattr(raw, "stop_price", None)),
    )


def build_order_data(request: OrderRequest) -> Any:
    """Translate an :class:`OrderRequest` into the matching Alpaca request object."""
    from alpaca.trading.enums import OrderSide as AlpacaSide
    from alpaca.trading.enums import TimeInForce as AlpacaTIF
    from alpaca.trading.requests import (
        LimitOrderRequest,
        MarketOrderRequest,
        StopLimitOrderRequest,
        StopOrderRequest,
    )

    side = AlpacaSide.BUY if request.side is OrderSide.BUY else AlpacaSide.SELL
    tif = AlpacaTIF(request.time_in_force.value)
    common: dict[str, Any] = {
        "symbol": request.symbol,
        "side": side,
        "time_in_force": tif,
        "client_order_id": request.client_order_id,
    }
    if request.qty is not None:
        common["qty"] = float(request.qty)
    if request.notional is not None:
        common["notional"] = float(request.notional)

    if request.type is OrderType.MARKET:
        return MarketOrderRequest(**common)
    if request.type is OrderType.LIMIT:
        return LimitOrderRequest(limit_price=float(request.limit_price), **common)  # type: ignore[arg-type]
    if request.type is OrderType.STOP:
        return StopOrderRequest(stop_price=float(request.stop_price), **common)  # type: ignore[arg-type]
    return StopLimitOrderRequest(
        limit_price=float(request.limit_price),  # type: ignore[arg-type]
        stop_price=float(request.stop_price),  # type: ignore[arg-type]
        **common,
    )


class AlpacaBroker(BrokerInterface):
    """Broker interface backed by Alpaca's trading API (paper by default)."""

    def __init__(self, settings: Settings, client: TradingClient | None = None) -> None:
        self._settings = settings
        if client is not None:
            self._client = client
        else:
            from alpaca.trading.client import TradingClient

            self._client = TradingClient(
                api_key=settings.alpaca_api_key,
                secret_key=settings.alpaca_api_secret,
                paper=not settings.is_live,
            )

    def get_account(self) -> Account:
        try:
            return map_account(self._client.get_account())
        except Exception as exc:  # noqa: BLE001 - normalize SDK errors at the seam
            raise BrokerError(f"get_account failed: {exc}") from exc

    def get_positions(self) -> list[Position]:
        try:
            return [map_position(p) for p in self._client.get_all_positions()]
        except Exception as exc:  # noqa: BLE001
            raise BrokerError(f"get_positions failed: {exc}") from exc

    def get_position(self, symbol: str) -> Position | None:
        try:
            return map_position(self._client.get_open_position(symbol))
        except Exception as exc:  # noqa: BLE001 - Alpaca raises if no open position
            if "position does not exist" in str(exc).lower() or "404" in str(exc):
                return None
            raise BrokerError(f"get_position({symbol}) failed: {exc}") from exc

    def submit_order(self, request: OrderRequest) -> Order:
        try:
            order_data = build_order_data(request)
            return map_order(self._client.submit_order(order_data=order_data))
        except Exception as exc:  # noqa: BLE001
            raise BrokerError(f"submit_order({request.symbol}) failed: {exc}") from exc

    def get_order(self, order_id: str) -> Order:
        try:
            return map_order(self._client.get_order_by_id(order_id))
        except Exception as exc:  # noqa: BLE001
            raise BrokerError(f"get_order({order_id}) failed: {exc}") from exc

    def get_order_by_client_id(self, client_order_id: str) -> Order | None:
        try:
            return map_order(self._client.get_order_by_client_id(client_order_id))
        except Exception as exc:  # noqa: BLE001 - not found is not an error here
            if "404" in str(exc) or "not found" in str(exc).lower():
                return None
            raise BrokerError(f"get_order_by_client_id({client_order_id}) failed: {exc}") from exc

    def cancel_order(self, order_id: str) -> None:
        try:
            self._client.cancel_order_by_id(order_id)
        except Exception as exc:  # noqa: BLE001
            raise BrokerError(f"cancel_order({order_id}) failed: {exc}") from exc
