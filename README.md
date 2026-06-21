# SMA Trading & Co — Platform

A local-first, **multi-strategy / multi-broker / multi-user** algo-trading platform for Indian
markets (NIFTY options, equities, F&O). This is the re-architected successor to the original
single-file dashboard: a **PostgreSQL-backed Python (FastAPI) API** plus a **React (TypeScript +
Tailwind + shadcn/ui) sidebar dashboard**, all runnable with a single `docker compose up`.

> **Safety first:** the default execution mode is **PAPER**. Live broker trading is credential-gated
> and additionally guarded by a master live-enable switch and a kill switch.

---

## Why this exists

The original system worked but was *uncluttered and not built to scale*: a 6,300-line FastAPI app
persisting to flat JSON files, a 3,500-line single scrolling HTML page, hardcoded defaults, and
Windows-only run scripts. This rebuild keeps **100% of the business functionality** while making it:

- **Database-backed** — PostgreSQL via Docker, with versioned Alembic migrations.
- **Loosely coupled** — repository pattern, service layer, registry-driven broker adapters,
  injectable history provider; nothing hardcoded (all config via environment).
- **Rich & responsive UI** — React + shadcn/ui with sidebar navigation, dark/light theme, and dense
  data tables built for trading.
- **Documented & tested** — per-feature docs and a parity test suite that guards the audited P&L.

See [docs/migration-notes.md](docs/migration-notes.md) for a full before/after.

---

## Quick start

```bash
cd sma-platform
cp .env.example .env          # adjust if needed; defaults work out of the box
docker compose up --build
```

Then open:

| Service          | URL                              |
| ---------------- | -------------------------------- |
| Dashboard (UI)   | http://localhost:8080            |
| API              | http://localhost:8000/api/health |
| API docs (Swagger) | http://localhost:8000/docs     |
| PostgreSQL       | localhost:5432 (`sma`/`sma_password`) |

To import your existing data from the legacy JSON files, set `IMPORT_LEGACY_ON_START=true` in `.env`
before the first `docker compose up` (the legacy snapshot is mounted read-only at `/legacy`), or run
it any time:

```bash
docker compose exec backend python -m scripts.import_legacy_json
```

---

## Architecture at a glance

```
┌──────────────┐     HTTP/JSON      ┌─────────────────────────┐     SQL      ┌────────────┐
│  React SPA   │ ◀────────────────▶ │  FastAPI backend         │ ◀──────────▶ │ PostgreSQL │
│ (shadcn/ui)  │   /api (CORS)      │  routers → services →    │  SQLAlchemy  │            │
│  sidebar nav │                    │  repositories            │   + Alembic  └────────────┘
└──────────────┘                    │  strategies / backtest / │
                                     │  execution / risk /      │     WebSocket / REST
                                     │  telegram / brokers      │ ◀──────────────────────▶ FYERS / Shoonya
                                     └─────────────────────────┘                          (credential-gated)
```

Full detail: [docs/architecture.md](docs/architecture.md).

---

## Repository layout

```
sma-platform/
  backend/      FastAPI app, SQLAlchemy models, Alembic, strategy/backtest engines, tests
  frontend/     React + TS + Vite + Tailwind + shadcn/ui (sidebar dashboard)
  docs/         Architecture, data model, per-feature docs, setup, operations, glossary
  docker-compose.yml
  .env.example
```

---

## Documentation index

- [docs/tech-stack.md](docs/tech-stack.md) — **every technology used, why, and how it fits together** (learning-oriented)
- [docs/commands-reference.md](docs/commands-reference.md) — **every command to build/run/test/expose this project**, explained
- [docs/architecture.md](docs/architecture.md) — system & module design
- [docs/data-model.md](docs/data-model.md) — tables, ER overview, JSON→Postgres mapping
- [docs/setup.md](docs/setup.md) — local dev, env vars, importing existing data
- [docs/operations.md](docs/operations.md) — FYERS reconnect, troubleshooting, backups
- [docs/strategy-rules.md](docs/strategy-rules.md) — exact SMA_1 / SMA_2 rules
- [docs/user-guide.md](docs/user-guide.md) — how to use each screen
- [docs/glossary.md](docs/glossary.md) — trading terms
- [docs/migration-notes.md](docs/migration-notes.md) — what changed vs the legacy build
- [docs/features/](docs/features/) — one document per feature
- [docs/api-reference.md](docs/api-reference.md) — endpoint reference

---

## Development phases — all complete ✅

The migration shipped in verifiable phases (each ran end-to-end before the next), one
git commit per phase:

0. **Foundation** ✅ — Docker, Postgres, config, data model, legacy import, app shell
1. **Core slice** ✅ — Dashboard, Strategies, Instruments, Trades, Brokers/Users, Risk, Scheduler
2. **Market data & execution** ✅ — FYERS auth/feed, candle builder, paper engine, symbol search
3. **Telegram Trade Bridge** ✅ — command parser, config, command log + CSV
4. **Backtest & Audit** ✅ — FYERS history backtests, P&L reconciliation reports (xlsx/csv)
5. **Mini-Trader & polish** ✅ — floating command/live-trade overlay, responsive polish

All 12 sidebar screens are live. Credential-gated items (live FYERS/Shoonya orders,
INDstocks data, Telegram send/Telethon monitor) are wired but require your secrets;
paper trading, backtests, audits and symbol search work without them.
