"""Command-line entry point.

Phase 0 ships a minimal ``status`` command that loads settings and configures logging, proving the
package imports and wires together cleanly. Later phases add ``backtest`` and ``paper`` subcommands
(see 02-roadmap.md). Live mode is hard-gated (ADR-008): it requires both ``TRADINGBOT_MODE=live``
and an interactive confirmation before any live path runs.
"""

from __future__ import annotations

import argparse
import sys

from tradingbot import __version__
from tradingbot.config import Mode, Settings, load_settings
from tradingbot.logging import configure_logging, get_logger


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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tradingbot", description="Automated trading bot.")
    parser.add_argument("--version", action="version", version=f"tradingbot {__version__}")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("status", help="Load settings, configure logging, print current status.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    settings = load_settings()
    configure_logging(level=settings.log_level, json_logs=settings.log_json)

    command = args.command or "status"
    if command == "status":
        return cmd_status(settings)

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
