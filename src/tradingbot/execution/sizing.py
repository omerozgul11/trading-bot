"""Position sizing for the engine (Phase 4 baseline).

A ``SizingPolicy`` turns an aggregated signal + account/position state into a concrete
:class:`OrderRequest` (or None). Phase 4 ships a simple long-only policy so backtests produce
trades and an equity curve; Phase 5's risk manager will layer limits/stops on top via the same hook.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Protocol

from tradingbot.brokers.base import OrderRequest, Position
from tradingbot.enums import OrderSide, Signal


class SizingPolicy(Protocol):
    """Decide the order (if any) to realize ``signal`` given current state."""

    def order_for(
        self,
        symbol: str,
        signal: Signal,
        equity: Decimal,
        position: Position | None,
        price: Decimal,
    ) -> OrderRequest | None: ...


class FixedFractionSizing:
    """Long-only: BUY allocates ``fraction`` of equity (whole shares); SELL flattens any long.

    Already-long BUYs and flat SELLs are no-ops, so repeated same-direction signals don't churn.
    """

    def __init__(self, fraction: float = 0.95) -> None:
        if not 0 < fraction <= 1:
            raise ValueError("fraction must be in (0, 1]")
        self._fraction = Decimal(str(fraction))

    def order_for(
        self,
        symbol: str,
        signal: Signal,
        equity: Decimal,
        position: Position | None,
        price: Decimal,
    ) -> OrderRequest | None:
        held = position.qty if position is not None else Decimal(0)
        if signal is Signal.BUY:
            if held > 0 or price <= 0:
                return None
            qty = int((equity * self._fraction) / price)
            if qty <= 0:
                return None
            return OrderRequest(symbol=symbol, side=OrderSide.BUY, qty=Decimal(qty))
        if signal is Signal.SELL:
            if held > 0:
                return OrderRequest(symbol=symbol, side=OrderSide.SELL, qty=held)
            return None
        return None
