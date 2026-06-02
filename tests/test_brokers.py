"""Phase 1 broker tests: OrderRequest validation, Alpaca mapping, adapter via a fake client."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from tradingbot.brokers import BrokerInterface
from tradingbot.brokers.alpaca import (
    AlpacaBroker,
    build_order_data,
    map_account,
    map_order,
    map_position,
)
from tradingbot.brokers.base import BrokerError, OrderRequest
from tradingbot.config import Settings
from tradingbot.enums import Mode, OrderSide, OrderStatus, OrderType

# --- OrderRequest validation ---------------------------------------------------------------


def test_order_request_requires_qty_xor_notional() -> None:
    with pytest.raises(ValueError):
        OrderRequest(symbol="AAPL", side=OrderSide.BUY)  # neither
    with pytest.raises(ValueError):
        OrderRequest(symbol="AAPL", side=OrderSide.BUY, qty=Decimal(1), notional=Decimal(100))


def test_order_request_positive_amounts() -> None:
    with pytest.raises(ValueError):
        OrderRequest(symbol="AAPL", side=OrderSide.BUY, qty=Decimal(0))
    with pytest.raises(ValueError):
        OrderRequest(symbol="AAPL", side=OrderSide.BUY, notional=Decimal(-5))


def test_limit_and_stop_require_prices() -> None:
    with pytest.raises(ValueError):
        OrderRequest(symbol="AAPL", side=OrderSide.BUY, qty=Decimal(1), type=OrderType.LIMIT)
    with pytest.raises(ValueError):
        OrderRequest(symbol="AAPL", side=OrderSide.BUY, qty=Decimal(1), type=OrderType.STOP)
    # Valid:
    OrderRequest(
        symbol="AAPL",
        side=OrderSide.BUY,
        qty=Decimal(1),
        type=OrderType.LIMIT,
        limit_price=Decimal("190.50"),
    )


def test_notional_only_for_market() -> None:
    with pytest.raises(ValueError):
        OrderRequest(
            symbol="AAPL",
            side=OrderSide.BUY,
            notional=Decimal(100),
            type=OrderType.LIMIT,
            limit_price=Decimal(190),
        )


# --- Mapping helpers -----------------------------------------------------------------------


def _raw_account() -> SimpleNamespace:
    return SimpleNamespace(
        account_number="PA123",
        equity="100000.50",
        cash="50000.00",
        buying_power="200000.00",
        currency="USD",
        pattern_day_trader=False,
        trading_blocked=False,
    )


def _raw_position() -> SimpleNamespace:
    return SimpleNamespace(
        symbol="AAPL",
        qty="-10",
        avg_entry_price="190.00",
        market_value="-1850.00",
        unrealized_pl="50.00",
        current_price="185.00",
    )


def _raw_order(status: str = "filled") -> SimpleNamespace:
    return SimpleNamespace(
        id="ord-1",
        symbol="AAPL",
        side="buy",
        order_type="market",
        status=status,
        qty="10",
        filled_qty="10",
        client_order_id="cid-1",
        filled_avg_price="191.23",
        submitted_at=datetime(2026, 6, 2, tzinfo=UTC),
        limit_price=None,
        stop_price=None,
    )


def test_map_account() -> None:
    acct = map_account(_raw_account())
    assert acct.account_number == "PA123"
    assert acct.equity == Decimal("100000.50")
    assert acct.currency == "USD"


def test_map_position_short() -> None:
    pos = map_position(_raw_position())
    assert pos.symbol == "AAPL"
    assert pos.qty == Decimal("-10")
    assert pos.is_short and not pos.is_long


def test_map_order_status_and_fields() -> None:
    order = map_order(_raw_order("partially_filled"))
    assert order.side is OrderSide.BUY
    assert order.type is OrderType.MARKET
    assert order.status is OrderStatus.PARTIALLY_FILLED
    assert order.is_open is True
    assert order.filled_avg_price == Decimal("191.23")


def test_map_order_unknown_status_falls_back() -> None:
    assert map_order(_raw_order("some_new_status")).status is OrderStatus.UNKNOWN


def test_build_order_data_market_and_limit() -> None:
    market = build_order_data(
        OrderRequest(symbol="AAPL", side=OrderSide.BUY, qty=Decimal(3), client_order_id="c1")
    )
    assert market.symbol == "AAPL"
    assert float(market.qty) == 3.0

    limit = build_order_data(
        OrderRequest(
            symbol="AAPL",
            side=OrderSide.SELL,
            qty=Decimal(2),
            type=OrderType.LIMIT,
            limit_price=Decimal("195.00"),
        )
    )
    assert float(limit.limit_price) == 195.0


# --- AlpacaBroker against a fake client ----------------------------------------------------


class _FakeClient:
    def __init__(self) -> None:
        self.canceled: list[str] = []

    def get_account(self) -> Any:
        return _raw_account()

    def get_all_positions(self) -> list[Any]:
        return [_raw_position()]

    def get_open_position(self, symbol: str) -> Any:
        if symbol == "NONE":
            raise RuntimeError("position does not exist")
        return _raw_position()

    def submit_order(self, order_data: Any) -> Any:
        return _raw_order("accepted")

    def get_order_by_id(self, order_id: str) -> Any:
        return _raw_order()

    def get_order_by_client_id(self, client_order_id: str) -> Any:
        if client_order_id == "missing":
            raise RuntimeError("404 not found")
        return _raw_order()

    def cancel_order_by_id(self, order_id: str) -> None:
        self.canceled.append(order_id)


def _broker(client: Any) -> AlpacaBroker:
    settings = Settings(_env_file=None, mode=Mode.PAPER)  # type: ignore[call-arg]
    return AlpacaBroker(settings, client=client)


def test_alpaca_broker_implements_interface() -> None:
    broker = _broker(_FakeClient())
    assert isinstance(broker, BrokerInterface)


def test_broker_reads_and_orders() -> None:
    broker = _broker(_FakeClient())
    assert broker.get_account().equity == Decimal("100000.50")
    assert len(broker.get_positions()) == 1
    order = broker.submit_order(
        OrderRequest(symbol="AAPL", side=OrderSide.BUY, qty=Decimal(1), client_order_id="x")
    )
    assert order.status is OrderStatus.ACCEPTED


def test_get_position_none_when_flat() -> None:
    assert _broker(_FakeClient()).get_position("NONE") is None


def test_get_order_by_client_id_none_when_missing() -> None:
    assert _broker(_FakeClient()).get_order_by_client_id("missing") is None


def test_cancel_order_delegates() -> None:
    client = _FakeClient()
    _broker(client).cancel_order("ord-1")
    assert client.canceled == ["ord-1"]


def test_broker_wraps_errors() -> None:
    class Boom:
        def get_account(self) -> Any:
            raise RuntimeError("network down")

    with pytest.raises(BrokerError):
        _broker(Boom()).get_account()
