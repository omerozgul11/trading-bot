"""Command-line entry point.

Phase 0 ships a minimal ``status`` command that loads settings and configures logging, proving the
package imports and wires together cleanly. Later phases add ``backtest`` and ``paper`` subcommands
(see 02-roadmap.md). Live mode is hard-gated (ADR-008): it requires both ``TRADINGBOT_MODE=live``
and an interactive confirmation before any live path runs.
"""

from __future__ import annotations

import argparse
import sys
from typing import TYPE_CHECKING

from tradingbot import __version__
from tradingbot.config import Mode, Settings, load_settings
from tradingbot.logging import configure_logging, get_logger

if TYPE_CHECKING:
    import pandas as pd

    from tradingbot.strategies.base import Strategy


def confirm_live(settings: Settings, *, stream_in: object = sys.stdin) -> bool:
    """Fail-closed interactive confirmation for live mode (ADR-008).

    Returns True only if mode is live AND the operator types the exact confirmation phrase. Paper
    mode never prompts and returns False (no live path taken).
    """
    if settings.mode is not Mode.LIVE:
        return False
    if not getattr(stream_in, "isatty", lambda: False)():
        # No interactive terminal -> cannot confirm -> fail closed.
        return False
    answer = input("LIVE MODE requested. Type 'I UNDERSTAND' to trade real money: ")
    return answer.strip() == "I UNDERSTAND"


def cmd_status(settings: Settings) -> int:
    log = get_logger("tradingbot.cli")
    log.info(
        "status",
        version=__version__,
        mode=settings.mode.value,
        base_url=settings.alpaca_base_url,
        alpaca_key_set=bool(settings.alpaca_api_key),
        db_path=str(settings.db_path),
    )
    return 0


def _demo_bars(n: int = 300, seed: int = 7) -> pd.DataFrame:
    """Deterministic synthetic OHLCV (trend + noise) so `backtest --demo` runs without keys."""
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(seed)
    index = pd.date_range("2024-01-01", periods=n, freq="D", tz="UTC")
    drift = np.linspace(0.0, 0.5, n)
    noise = rng.normal(0.0, 0.01, n).cumsum()
    close = pd.Series(100.0 * np.exp(0.4 * drift + noise), index=index)
    return pd.DataFrame(
        {
            "open": close.shift(1).fillna(close.iloc[0]),
            "high": close * 1.005,
            "low": close * 0.995,
            "close": close,
            "volume": pd.Series([1_000_000.0] * n, index=index),
        }
    )


def _load_bars(settings: Settings, symbol: str, timeframe: str) -> pd.DataFrame | None:
    """Load bars from the Parquet cache, falling back to Alpaca if keys are configured."""
    from tradingbot.data.base import BarTimeframe, bars_to_frame
    from tradingbot.data.cache import ParquetBarCache

    tf = BarTimeframe(timeframe)
    cache = ParquetBarCache(root="data/cache")
    bars = cache.load(symbol, tf)
    if not bars and settings.alpaca_api_key:
        from datetime import UTC, datetime, timedelta

        from tradingbot.data.alpaca_data import AlpacaData

        provider = AlpacaData(settings, cache=cache)
        bars = provider.get_history(symbol, tf, datetime.now(UTC) - timedelta(days=365))
    return bars_to_frame(bars) if bars else None


def _build_strategy(args: argparse.Namespace) -> Strategy:
    from tradingbot.strategies import (
        ConfluenceStrategy,
        MovingAverageCrossover,
        RsiFactor,
        RsiThreshold,
        TrendFactor,
        VwapFactor,
    )

    if args.strategy == "rsi":
        return RsiThreshold()
    if args.strategy == "confluence":
        return ConfluenceStrategy([TrendFactor(), RsiFactor(), VwapFactor()], mode="all")
    return MovingAverageCrossover(fast=args.fast, slow=args.slow, ma="ema")


def cmd_backtest(args: argparse.Namespace, settings: Settings) -> int:
    from tradingbot.brokers.simulated import SimulatedBroker
    from tradingbot.execution.engine import Engine

    log = get_logger("tradingbot.cli")
    if args.demo:
        bars = _demo_bars()
    else:
        bars = _load_bars(settings, args.symbol, args.timeframe)
        if bars is None or len(bars) == 0:
            log.error(
                "backtest_no_data",
                symbol=args.symbol,
                hint="pass --demo, set Alpaca keys, or populate data/cache",
            )
            return 1

    risk = None
    if args.risk:
        from tradingbot.risk.manager import RiskManager

        risk = RiskManager.from_settings(settings)

    strategy = _build_strategy(args)
    engine = Engine(SimulatedBroker(starting_cash=args.cash), [strategy], risk=risk)
    result = engine.run_backtest(args.symbol, bars)
    m = result.metrics
    log.info(
        "backtest_result",
        strategy=strategy.name,
        symbol=args.symbol,
        bars=len(bars),
        total_return=round(m.total_return, 4),
        max_drawdown=round(m.max_drawdown, 4),
        win_rate=round(m.win_rate, 4),
        num_trades=m.num_trades,
        final_equity=round(m.final_equity, 2),
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tradingbot", description="Automated trading bot.")
    parser.add_argument("--version", action="version", version=f"tradingbot {__version__}")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("status", help="Load settings, configure logging, print current status.")

    bt = sub.add_parser("backtest", help="Backtest a strategy over historical (or demo) bars.")
    bt.add_argument("--symbol", default="AAPL")
    bt.add_argument("--timeframe", default="1Day")
    bt.add_argument("--strategy", choices=["ma", "rsi", "confluence"], default="ma")
    bt.add_argument("--fast", type=int, default=20)
    bt.add_argument("--slow", type=int, default=50)
    bt.add_argument("--cash", type=float, default=100_000.0)
    bt.add_argument("--demo", action="store_true", help="Use deterministic synthetic data.")
    bt.add_argument("--risk", action="store_true", help="Apply the risk manager + kill switch.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    settings = load_settings()
    configure_logging(level=settings.log_level, json_logs=settings.log_json)

    command = args.command or "status"
    if command == "status":
        return cmd_status(settings)
    if command == "backtest":
        return cmd_backtest(args, settings)

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
