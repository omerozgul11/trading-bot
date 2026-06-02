"""Risk manager (01-architecture.md §5, 04-risk-and-safety.md).

Sits between aggregation and the order manager: turns an aggregated signal into either a sized,
stop-attached order **intent** or a **block** with a reason. Fail closed — when the kill switch is
tripped, the daily loss limit is breached, buying power is short, or inputs are invalid, entries are
refused. Exits (flatten) are always allowed, since they reduce risk.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from tradingbot.brokers.base import Account, OrderRequest, Position
from tradingbot.config import Settings
from tradingbot.enums import OrderSide, Signal
from tradingbot.risk.kill_switch import KillSwitch


@dataclass(frozen=True)
class RiskDecision:
    """Outcome of a risk evaluation: an approved order intent, or a block with a reason."""

    approved: bool
    order: OrderRequest | None
    reason: str
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None

    @classmethod
    def block(cls, reason: str) -> RiskDecision:
        return cls(approved=False, order=None, reason=reason)


class RiskManager:
    """Conservative, fail-closed position sizing and limit enforcement."""

    def __init__(
        self,
        *,
        max_position_pct: float = 0.05,
        risk_per_trade_pct: float = 0.01,
        daily_loss_limit_pct: float = 0.03,
        max_drawdown_pct: float = 0.10,
        stop_loss_pct: float = 0.02,
        take_profit_pct: float | None = None,
        kill_switch: KillSwitch | None = None,
    ) -> None:
        for name, val in (
            ("max_position_pct", max_position_pct),
            ("risk_per_trade_pct", risk_per_trade_pct),
            ("daily_loss_limit_pct", daily_loss_limit_pct),
            ("stop_loss_pct", stop_loss_pct),
        ):
            if not 0 < val <= 1:
                raise ValueError(f"{name} must be in (0, 1]")
        if take_profit_pct is not None and take_profit_pct <= 0:
            raise ValueError("take_profit_pct must be positive")

        self._max_position_pct = Decimal(str(max_position_pct))
        self._risk_per_trade_pct = Decimal(str(risk_per_trade_pct))
        self._daily_loss_limit_pct = Decimal(str(daily_loss_limit_pct))
        self._stop_loss_pct = Decimal(str(stop_loss_pct))
        self._take_profit_pct = Decimal(str(take_profit_pct)) if take_profit_pct else None
        self._kill = kill_switch if kill_switch is not None else KillSwitch(max_drawdown_pct)

        self._day: date | None = None
        self._day_start_equity: Decimal | None = None

    @classmethod
    def from_settings(cls, settings: Settings, **overrides: object) -> RiskManager:
        params: dict[str, object] = {
            "max_position_pct": settings.max_position_pct,
            "risk_per_trade_pct": settings.risk_per_trade_pct,
            "daily_loss_limit_pct": settings.daily_loss_limit_pct,
            "max_drawdown_pct": settings.max_drawdown_pct,
        }
        params.update(overrides)
        return cls(**params)  # type: ignore[arg-type]

    @property
    def kill_switch(self) -> KillSwitch:
        return self._kill

    def update_equity(self, equity: Decimal, *, day: date | None = None) -> None:
        """Feed the latest equity each cycle: drives the kill switch and daily-loss baseline."""
        self._kill.update(equity)
        if day is not None and day != self._day:
            self._day = day
            self._day_start_equity = equity

    def daily_loss_breached(self, equity: Decimal) -> bool:
        if self._day_start_equity is None or self._day_start_equity <= 0:
            return False
        change = (equity - self._day_start_equity) / self._day_start_equity
        return change <= -self._daily_loss_limit_pct

    @property
    def halted(self) -> bool:
        """True if no new entries are allowed (kill switch tripped)."""
        return self._kill.is_tripped

    def evaluate(
        self,
        symbol: str,
        signal: Signal,
        price: Decimal,
        account: Account,
        position: Position | None,
    ) -> RiskDecision:
        """Return a sized, stop-attached entry order, an exit order, or a block."""
        held = position.qty if position is not None else Decimal(0)

        # Exits always allowed (they reduce risk).
        if signal is Signal.SELL:
            if held > 0:
                return RiskDecision(
                    approved=True,
                    order=OrderRequest(symbol=symbol, side=OrderSide.SELL, qty=held),
                    reason="exit: flatten long",
                )
            return RiskDecision.block("no long position to exit")

        if signal is not Signal.BUY:
            return RiskDecision.block("hold")

        # --- entry gating (fail closed) ---
        if price <= 0 or account.equity <= 0:
            return RiskDecision.block("invalid price or equity")
        if self._kill.is_tripped:
            return RiskDecision.block(f"kill switch tripped: {self._kill.reason}")
        if self.daily_loss_breached(account.equity):
            return RiskDecision.block("daily loss limit breached")
        if held > 0:
            return RiskDecision.block("already in position (no pyramiding)")

        stop_loss = price * (Decimal(1) - self._stop_loss_pct)
        risk_per_share = price - stop_loss
        if risk_per_share <= 0:
            return RiskDecision.block("non-positive stop distance")

        equity = account.equity
        qty_by_risk = (equity * self._risk_per_trade_pct) / risk_per_share
        qty_by_position = (equity * self._max_position_pct) / price
        bp = account.buying_power
        qty_by_buying_power = bp / price if bp > 0 else Decimal(0)
        qty = int(min(qty_by_risk, qty_by_position, qty_by_buying_power))
        if qty <= 0:
            return RiskDecision.block("sized below 1 share (limits or buying power)")

        take_profit = None
        if self._take_profit_pct is not None:
            take_profit = price * (Decimal(1) + self._take_profit_pct)
        return RiskDecision(
            approved=True,
            order=OrderRequest(symbol=symbol, side=OrderSide.BUY, qty=Decimal(qty)),
            reason="approved entry",
            stop_loss=stop_loss,
            take_profit=take_profit,
        )
