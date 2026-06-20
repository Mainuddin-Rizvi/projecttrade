# Architecture

## Goals

SMA Trading & Co is a local-first algo-trading platform for **paper and live** trading. Design targets
(unchanged from the original vision, now realised on a scalable stack):

- Multi-user, multi-broker, multi-strategy
- Live paper trading driven by a real broker feed
- Real automated trading behind risk controls
- Broker adapters for easy future expansion
- A rich web dashboard for control and monitoring

## High-level flow

```
Broker WebSocket Feed (FYERS)
        │
Market Data Engine ── builds 5s/1m/3m/5m/15m candles
        │
Strategy Engine ── SMA_1, SMA_2, multi-condition builder
        │
Risk Manager ── kill switch, daily-loss, per-order, master-live
        │
Execution Engine ── Paper broker (default) | Live broker adapter (credential-gated)
        │
Trade Log / Dashboard / Telegram alerts
```

## Layered backend

The legacy code mixed HTTP handling, business logic, and file I/O in one 1,660-line module. The new
backend is layered so each concern is replaceable and testable:

| Layer | Folder | Responsibility |
| --- | --- | --- |
| **API** | `app/api/` | FastAPI routers, one per feature. Thin: validate, call a service, shape the response. Paths preserved under `/api`. |
| **Services** | `app/services/` | Business logic / orchestration. No FastAPI or SQL imports leak past here. |
| **Repositories** | `app/db/repositories.py` | Data access. Map ORM rows ↔ domain DTOs. Replaces the legacy JSON file I/O. |
| **Domain** | `app/domain/` | Pydantic DTOs + enums (ported verbatim — the contract). |
| **Engines** | `app/strategies/`, `app/backtest/`, `app/execution/`, `app/risk/`, `app/marketdata/` | Pure trading logic, ported verbatim to preserve audited behaviour. |
| **Brokers** | `app/brokers/` | Adapter interface + registry (FYERS / Shoonya / Paper / INDstocks). |
| **Integrations** | `app/integrations/` | Telegram Trade Bridge. |
| **Core** | `app/core/` | Config (pydantic-settings), DB session, logging, credential crypto. |

## Loose coupling, no hardcoding

- **Configuration**: `app/core/config.py` reads everything from the environment. DB URL, ports,
  broker/Telegram credentials, market hours, the capital ladder, default risk limits, and the
  demo-seed toggle are all env-driven. There are **no hardcoded users, paths, or secrets** in
  business code.
- **Persistence**: SQLAlchemy 2.x + Alembic. Free-form dicts (strategy config, telegram config,
  backtest payloads) are stored as JSONB to migrate losslessly from the JSON files.
- **Broker registry** (`app/brokers/registry.py`): adding a broker = add an adapter class + one
  `register()` call. The execution engine and UI derive the supported broker list from the registry.
- **Injectable history provider**: `BacktestEngine(history_provider=…)` decouples the engine from
  FYERS, so it runs offline in tests.
- **Risk is pure**: `risk.manager.check_order(request, limits, kill_switch)` takes state explicitly
  instead of reading a global singleton.

## Frontend

- **React + TypeScript + Vite**, styled with **Tailwind + shadcn/ui** components.
- **Sidebar navigation** (`src/app/AppShell.tsx`, `src/app/nav.ts`) replaces the single scrolling
  page. Collapsible on desktop, drawer on mobile; dark/light theme.
- **TanStack Query** for server state; a typed **axios** client (`src/lib/api.ts`) whose base URL is
  injected at build time (`VITE_API_BASE_URL`).
- **Feature folders** under `src/features/` — one per sidebar screen.

## Execution modes

Each strategy instance runs in one of: `OFF`, `DRY_RUN`, `PAPER` (default), `LIVE`. Live requires
configured broker credentials **and** the master-live switch on. The kill switch overrides everything.

## Deployment

Three Docker services (`docker-compose.yml`): `postgres`, `backend` (migrations run on start via
`entrypoint.sh`, then uvicorn), and `frontend` (Vite build served by nginx with SPA fallback).
