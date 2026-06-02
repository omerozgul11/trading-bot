"""In-memory simulated broker for backtesting (ADR-002).

Implements the same :class:`BrokerInterface` as :class:`~tradingbot.brokers.alpaca.AlpacaBroker`, so
the engine drives it with identical code. Market orders fill immediately at the symbol's current
price (set by the engine from the bar being processed). Tracks cash, signed positions with a
weighted-average entry, realized P&L per closing trade (for win-rate), and dedupes on
``client_order_id`` (ADR-007).
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from tradingbot.brokers.base import (
    Account,
    BrokerError,
    BrokerInterface,
    Order,
    OrderRequest,
    Position,
)
from tradingbot.enums import OrderSide, OrderStatus, OrderType


class SimulatedBroker(BrokerInterface):
    """A deterministic fill simulator backed by current per-symbol prices."""

    def __init__(self, starting_cash: Decimal | float = 100_000) -> None:
        self._cash = Decimal(str(starting_cash))
        self._prices: dict[str, Decimal] = {}
        # symbol -> (signed_qty, avg_entry_price)
        self._positions: dict[str, tuple[Decimal, Decimal]] = {}
        self._orders: dict[str, Order] = {}
        self._by_client_id: dict[str, Order] = {}
        self._closed_trade_pnls: list[Decimal] = []
        self._realized_pnl = Decimal(0)
        self._seq = 0

    # --- engine hooks ---------------------------------------------------------------------

    def set_price(self, symbol: str, price: Decimal | float) -> None:
        """Set the current mark price used for fills and position valuation."""
        self._prices[symbol] = Decimal(str(price))

    @property
    def closed_trade_pnls(self) -> list[Decimal]:
        return list(self._closed_trade_pnls)

    @property
    def realized_pnl(self) -> Decimal:
        return self._realized_pnl

    # --- BrokerInterface ------------------------------------------------------------------

    def get_account(self) -> Account:
        equity = self._cash + sum(
            (qty * self._prices.get(sym, avg) for sym, (qty, avg) in self._positions.items()),
            Decimal(0),
        )
        return Account(
            account_number="SIM",
            equity=equity,
            cash=self._cash,
            buying_power=self._cash,
            currency="USD",
        )

    def get_positions(self) -> list[Position]:
        return [self._position(sym) for sym, (qty, _) in self._positions.items() if qty != 0]

    def get_position(self, symbol: str) -> Position | None:
        entry = self._positions.get(symbol)
        if entry is None or entry[0] == 0:
            return None
        return self._position(symbol)

    def _position(self, symbol: str) -> Position:
        qty, avg = self._positions[symbol]
        price = self._prices.get(symbol, avg)
        return Position(
            symbol=symbol,
            qty=qty,
            avg_entry_price=avg,
            market_value=qty * price,
            unrealized_pl=(price - avg) * qty,
            current_price=price,
        )

    def submit_order(self, request: OrderRequest) -> Order:
        if request.type is not OrderType.MARKET:
            raise BrokerError("SimulatedBroker supports market orders only")
        if request.client_order_id is not None:
            existing = self._by_client_id.get(request.client_order_id)
            if existing is not None:
                return existing  # idempotent: do not re-fill a duplicate (ADR-007)
        if request.symbol not in self._prices:
            raise BrokerError(f"no price set for {request.symbol}; call set_price first")

        price = self._prices[request.symbol]
        qty = request.qty if request.qty is not None else (request.notional or Decimal(0)) / price
        self._apply_fill(request.symbol, request.side, qty, price)

        self._seq += 1
        order = Order(
            id=f"sim-{self._seq}",
            symbol=request.symbol,
            side=request.side,
            type=OrderType.MARKET,
            status=OrderStatus.FILLED,
            qty=qty,
            filled_qty=qty,
            client_order_id=request.client_order_id,
            filled_avg_price=price,
            submitted_at=datetime.now(UTC),
        )
        self._orders[order.id] = order
        if request.client_order_id is not None:
            self._by_client_id[request.client_order_id] = order
        return order

    def get_order(self, order_id: str) -> Order:
        order = self._orders.get(order_id)
        if order is None:
            raise BrokerError(f"unknown order {order_id}")
        return order

    def get_order_by_client_id(self, client_order_id: str) -> Order | None:
        return self._by_client_id.get(client_order_id)

    def cancel_order(self, order_id: str) -> None:
        if order_id not in self._orders:
            raise BrokerError(f"unknown order {order_id}")
        # Market orders fill immediately; nothing to cancel.

    # --- internals ------------------------------------------------------------------------

    def _apply_fill(self, symbol: str, side: OrderSide, qty: Decimal, price: Decimal) -> None:
        signed = qty if side is OrderSide.BUY else -qty
        old_qty, avg = self._positions.get(symbol, (Decimal(0), Decimal(0)))
        new_qty = old_qty + signed
        self._cash -= signed * price

        opening_or_increasing = old_qty == 0 or (old_qty > 0) == (signed > 0)
        if opening_or_increasing:
            if new_qty != 0:
                avg = (abs(old_qty) * avg + abs(signed) * price) / abs(new_qty)
        else:
            closing_qty = min(abs(signed), abs(old_qty))
            direction = Decimal(1) if old_qty > 0 else Decimal(-1)
            realized = (price - avg) * closing_qty * direction
            self._realized_pnl += realized
            self._closed_trade_pnls.append(realized)
            if abs(signed) > abs(old_qty):  # flipped through zero
                avg = price

        if new_qty == 0:
            avg = Decimal(0)
        self._positions[symbol] = (new_qty, avg)
