"""Phase 5 risk-manager tests: sizing, limits, SL/TP, fail-closed gating, engine integration."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from tradingbot.brokers.base import Account, OrderRequest, Position
from tradingbot.brokers.simulated import SimulatedBroker
from tradingbot.config import Settings
from tradingbot.enums import Mode, OrderSide, Signal
from tradingbot.execution.engine import Engine
from tradingbot.risk.kill_switch import KillSwitch
from tradingbot.risk.manager import RiskManager
from tradingbot.strategies import MovingAverageCrossover


def account(equity: float = 100_000, buying_power: float = 100_000) -> Account:
    return Account(
        account_number="SIM",
        equity=Decimal(str(equity)),
        cash=Decimal(str(buying_power)),
        buying_power=Decimal(str(buying_power)),
    )


def long_position(qty: int = 10, avg: float = 100.0) -> Position:
    return Position(
        symbol="AAPL",
        qty=Decimal(qty),
        avg_entry_price=Decimal(str(avg)),
        market_value=Decimal(str(qty * avg)),
        unrealized_pl=Decimal(0),
    )


# --- sizing & SL/TP -------------------------------------------------------------------------


def test_entry_is_sized_with_stop_attached() -> None:
    rm = RiskManager(max_position_pct=0.05, risk_per_trade_pct=0.01, stop_loss_pct=0.02)
    decision = rm.evaluate("AAPL", Signal.BUY, Decimal(100), account(), None)
    assert decision.approved
    assert decision.order is not None and decision.order.side is OrderSide.BUY
    # max_position cap binds: equity*0.05/price = 100000*0.05/100 = 50 shares.
    assert decision.order.qty == Decimal(50)
    assert decision.stop_loss == Decimal("98.00")


def test_take_profit_attached_when_configured() -> None:
    rm = RiskManager(take_profit_pct=0.06)
    decision = rm.evaluate("AAPL", Signal.BUY, Decimal(100), account(), None)
    assert decision.take_profit == Decimal("106.00")


def test_buying_power_limits_size() -> None:
    rm = RiskManager()
    decision = rm.evaluate("AAPL", Signal.BUY, Decimal(100), account(buying_power=50), None)
    assert not decision.approved  # < 1 share affordable


# --- gating (fail closed) -------------------------------------------------------------------


def test_blocks_when_already_in_position() -> None:
    rm = RiskManager()
    decision = rm.evaluate("AAPL", Signal.BUY, Decimal(100), account(), long_position())
    assert not decision.approved and "position" in decision.reason


def test_blocks_on_invalid_inputs() -> None:
    rm = RiskManager()
    assert not rm.evaluate("AAPL", Signal.BUY, Decimal(0), account(), None).approved
    assert not rm.evaluate("AAPL", Signal.BUY, Decimal(100), account(equity=0), None).approved


def test_daily_loss_limit_blocks_entries() -> None:
    rm = RiskManager(daily_loss_limit_pct=0.03)
    rm.update_equity(Decimal(100_000), day=date(2024, 1, 1))
    # Down 4% on the day -> breached.
    assert rm.daily_loss_breached(Decimal(96_000))
    decision = rm.evaluate("AAPL", Signal.BUY, Decimal(100), account(equity=96_000), None)
    assert not decision.approved and "daily loss" in decision.reason


def test_kill_switch_blocks_entries() -> None:
    ks = KillSwitch(0.10)
    rm = RiskManager(kill_switch=ks)
    rm.update_equity(Decimal(100_000), day=date(2024, 1, 1))
    rm.update_equity(Decimal(80_000), day=date(2024, 1, 1))  # trip
    assert ks.is_tripped
    decision = rm.evaluate("AAPL", Signal.BUY, Decimal(100), account(equity=80_000), None)
    assert not decision.approved and "kill switch" in decision.reason


# --- exits always allowed -------------------------------------------------------------------


def test_sell_flattens_long_even_when_halted() -> None:
    ks = KillSwitch(0.10)
    rm = RiskManager(kill_switch=ks)
    rm.update_equity(Decimal(100_000), day=date(2024, 1, 1))
    rm.update_equity(Decimal(80_000), day=date(2024, 1, 1))  # trip
    decision = rm.evaluate("AAPL", Signal.SELL, Decimal(100), account(), long_position(qty=7))
    assert decision.approved
    assert decision.order is not None and decision.order.qty == Decimal(7)


def test_sell_when_flat_is_blocked() -> None:
    rm = RiskManager()
    assert not rm.evaluate("AAPL", Signal.SELL, Decimal(100), account(), None).approved


# --- from_settings & engine integration -----------------------------------------------------


def test_from_settings_uses_configured_limits() -> None:
    settings = Settings(_env_file=None, mode=Mode.PAPER)  # type: ignore[call-arg]
    rm = RiskManager.from_settings(settings)
    decision = rm.evaluate("AAPL", Signal.BUY, Decimal(100), account(), None)
    assert decision.approved  # defaults are conservative but allow a small entry


def test_engine_blocks_entry_but_allows_exit_when_tripped() -> None:
    broker = SimulatedBroker(starting_cash=100_000)
    broker.set_price("AAPL", 100)
    ks = KillSwitch(0.10)
    rm = RiskManager(kill_switch=ks)
    rm.update_equity(Decimal(100_000), day=date(2024, 1, 1))
    rm.update_equity(Decimal(80_000), day=date(2024, 1, 1))  # trip
    engine = Engine(broker, [MovingAverageCrossover()], risk=rm)

    # Entry blocked while tripped.
    engine.execute("AAPL", datetime(2024, 1, 2, tzinfo=UTC), Signal.BUY, Decimal(100))
    assert broker.get_position("AAPL") is None

    # Seed a position directly, then a SELL must still flatten it (exit reduces risk).
    broker.submit_order(OrderRequest("AAPL", OrderSide.BUY, qty=Decimal(5)))
    engine.execute("AAPL", datetime(2024, 1, 3, tzinfo=UTC), Signal.SELL, Decimal(100))
    assert broker.get_position("AAPL") is None
