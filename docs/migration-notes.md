# Migration Notes — Legacy → Platform

## What changed

| Concern | Legacy | New platform |
| --- | --- | --- |
| Backend persistence | Flat JSON files (`strategies.json`, `paper_trades.json`, …) | **PostgreSQL** + SQLAlchemy + Alembic |
| Backend structure | One 1,660-line `routes.py`; logic + I/O mixed in handlers | Layered: API → services → repositories; pure engines |
| Frontend | One ~3,500-line scrolling HTML/JS/CSS page | **React + TS + Tailwind + shadcn/ui**, sidebar navigation |
| Config | Hardcoded user `mobas`, Windows paths, in-code defaults | **Env-driven** (`pydantic-settings`); seeds are optional/toggled |
| Brokers | Inline adapters | Registry-driven adapters (add one class to add a broker) |
| Run | Windows PowerShell scripts | `docker compose up` (Linux/macOS/Windows) |
| Tests | unittest, partly FYERS-coupled | pytest, engine decoupled via injectable history provider |
| Docs | A few markdown files | Architecture, data model, per-feature, setup, ops, glossary, API |

## What stayed the same (preserved contract)

- **All API paths** under `/api` (re-organised into feature routers, paths unchanged).
- **Domain DTOs & enums** — ported verbatim (`app/domain/`).
- **Strategy & backtest math** — ported **byte-for-byte** (`app/strategies/`, `app/backtest/`),
  including `trade_x_round`, `profit_trail_state`, fractal/15m re-entry rules, and charge model.
- **Execution modes** — `OFF / DRY_RUN / PAPER / LIVE`, paper default.
- **Business features** — strategies, instruments, brokers, paper execution, Telegram bridge,
  backtest, audit, risk, scheduler, mini-trader, symbols.

## Parity evidence

- `backend/tests/test_backtest_engine.py` — ported verbatim; asserts entry/re-entry, trailing-stop,
  profit-lock, rounding, and summary accounting.
- `backend/tests/test_backtest_parity.py` — runs the full `engine.run()` offline and asserts an
  exact hand-computed single-trade P&L plus capital-accounting invariants.
- The audited 12-Jun-2026 totals (combined **+₹13,967.38**) are reproducible given the original
  FYERS history; the Audit screen (Phase 4) reconciles stored vs recomputed P&L.

## Known constraints (by design)

- **Live broker order placement** (FYERS/Shoonya) and **INDstocks H-Level/OI** remain
  **credential-gated** — they need real secrets not present in the transfer, and were already gated
  in the legacy build. Paper trading is fully functional and testable without secrets.
- **Mini-Trader**: a browser tab cannot be a true always-on-top OS overlay across other apps. It
  ships as an in-app floating, draggable, state-cycling panel with full command + live-trade +
  CSL/BFP/EA functionality. A real cross-window overlay (with a global Shift+Z hotkey) is a
  documented optional follow-up via a Tauri/Electron desktop shell.
- **No login wall** this round — the schema is multi-user-ready; real authentication can be layered
  on later without data changes.

## Snapshot scope

Only the most complete legacy snapshot (`SMA_ALGO_Code_20260616_012326`) is migrated. The older
`012214` snapshot and the secondary `app/` scaffold are reference only.
