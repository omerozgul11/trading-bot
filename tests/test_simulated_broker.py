"""Phase 4 SimulatedBroker tests: fills, accounting, P&L, idempotency, validation."""

from __future__ import annotations

from decimal import Decimal

import pytest

from tradingbot.brokers import BrokerInterface
from tradingbot.brokers.base import BrokerError, OrderRequest
from tradingbot.brokers.simulated import SimulatedBroker
from tradingbot.enums import OrderSide, OrderStatus, OrderType


def test_implements_interface() -> None:
    assert isinstance(SimulatedBroker(), BrokerInterface)


def test_buy_then_sell_cash_and_pnl() -> None:
    b = SimulatedBroker(starting_cash=10_000)
    b.set_price("AAPL", 100)

    order = b.submit_order(OrderRequest("AAPL", OrderSide.BUY, qty=Decimal(10)))
    assert order.status is OrderStatus.FILLED
    assert order.filled_avg_price == Decimal(100)

    acct = b.get_account()
    assert acct.cash == Decimal(9_000)  # 10000 - 10*100
    assert acct.equity == Decimal(10_000)  # cash + 10*100

    pos = b.get_position("AAPL")
    assert pos is not None and pos.qty == Decimal(10) and pos.avg_entry_price == Decimal(100)

    b.set_price("AAPL", 110)
    assert b.get_account().equity == Decimal(10_100)  # unrealized gain

    b.submit_order(OrderRequest("AAPL", OrderSide.SELL, qty=Decimal(10)))
    assert b.get_position("AAPL") is None
    assert b.get_account().cash == Decimal(10_100)
    assert b.realized_pnl == Decimal(100)
    assert b.closed_trade_pnls == [Decimal(100)]


def test_idempotent_client_order_id_does_not_double_fill() -> None:
    b = SimulatedBroker(starting_cash=10_000)
    b.set_price("AAPL", 100)
    req = OrderRequest("AAPL", OrderSide.BUY, qty=Decimal(5), client_order_id="abc")

    o1 = b.submit_order(req)
    o2 = b.submit_order(req)
    assert o1.id == o2.id
    pos = b.get_position("AAPL")
    assert pos is not None and pos.qty == Decimal(5)
    assert b.get_account().cash == Decimal(9_500)


def test_notional_order_converts_to_shares() -> None:
    b = SimulatedBroker(starting_cash=10_000)
    b.set_price("AAPL", 100)
    b.submit_order(OrderRequest("AAPL", OrderSide.BUY, notional=Decimal(1_000)))
    pos = b.get_position("AAPL")
    assert pos is not None and pos.qty == Decimal(10)


def test_requires_price_before_order() -> None:
    b = SimulatedBroker()
    with pytest.raises(BrokerError):
        b.submit_order(OrderRequest("AAPL", OrderSide.BUY, qty=Decimal(1)))


def test_rejects_non_market_orders() -> None:
    b = SimulatedBroker()
    b.set_price("AAPL", 100)
    with pytest.raises(BrokerError):
        b.submit_order(
            OrderRequest(
                "AAPL", OrderSide.BUY, qty=Decimal(1), type=OrderType.LIMIT, limit_price=Decimal(99)
            )
        )


def test_get_order_roundtrip_and_unknown() -> None:
    b = SimulatedBroker(starting_cash=10_000)
    b.set_price("AAPL", 50)
    order = b.submit_order(OrderRequest("AAPL", OrderSide.BUY, qty=Decimal(2)))
    assert b.get_order(order.id).id == order.id
    with pytest.raises(BrokerError):
        b.get_order("nope")
