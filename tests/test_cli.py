"""Phase 0 CLI/logging smoke tests."""

from __future__ import annotations

import io

from tradingbot.cli import build_parser, confirm_live, main
from tradingbot.config import Mode, Settings


def _paper_settings() -> Settings:
    return Settings(_env_file=None, mode=Mode.PAPER)  # type: ignore[call-arg]


def test_parser_has_status_command() -> None:
    parser = build_parser()
    args = parser.parse_args(["status"])
    assert args.command == "status"


def test_main_status_runs_clean(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("tradingbot.cli.load_settings", _paper_settings)
    assert main(["status"]) == 0


def test_main_defaults_to_status(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("tradingbot.cli.load_settings", _paper_settings)
    assert main([]) == 0


def test_backtest_demo_runs(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("tradingbot.cli.load_settings", _paper_settings)
    assert main(["backtest", "--demo", "--strategy", "ma"]) == 0
    assert main(["backtest", "--demo", "--strategy", "confluence"]) == 0


def test_confirm_live_is_false_in_paper_mode() -> None:
    assert confirm_live(_paper_settings()) is False


def test_confirm_live_fails_closed_without_tty() -> None:
    live = Settings(  # type: ignore[call-arg]
        _env_file=None,
        mode=Mode.LIVE,
        alpaca_api_key="k",
        alpaca_api_secret="s",
        alpaca_base_url="https://api.alpaca.markets",
    )
    # A plain StringIO has no isatty() returning True -> cannot confirm -> fail closed.
    assert confirm_live(live, stream_in=io.StringIO()) is False
