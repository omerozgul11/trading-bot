# trading-bot

Modular, broker-agnostic automated trading bot (Python, **Alpaca paper-first**).

> **Planning / design docs live in the Obsidian vault, not here:**
> `/Users/omerozgul/Documents/Obsidian Vault/projects/trading-bot/`
> (`00-PRD.md`, `01-architecture.md`, `02-roadmap.md`, `03-decisions.md`, `04-risk-and-safety.md`).
> This repo holds **code only**. Keep the two strictly separate.

## Safety first

- Defaults to **paper** mode. Live trading requires `TRADINGBOT_MODE=live` **and** an interactive
  startup confirmation. Risk controls + kill switch **fail closed**. See `04-risk-and-safety.md`.

## Status

Phase 0 — scaffolding. See `02-roadmap.md` for the phased build plan (Phases 0–9).

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"        # base + dev tooling
cp .env.example .env           # then fill in real values (never commit .env)
```

Later phases add optional dependency groups: `broker`, `data`, `persistence`, `execution`, `webhook`.

## Layout

```
src/tradingbot/   # package source
tests/            # pytest suite
data/             # sqlite db + cached bars (gitignored)
logs/             # runtime logs (gitignored)
```

## Quality

```bash
ruff check .
mypy
pytest
```
