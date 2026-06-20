# Feature: Instruments

The instrument-centric view of deployments (`/instruments`) — every strategy that has
an assigned broker symbol, with quick ON/OFF.

## Shows

Row per assigned instrument: symbol, instrument name, expiry, strike/type, the
strategy running it, status, and an **ON/OFF** toggle (start/stop the deployment).

This is the same data as the Strategies deployments table, presented per-instrument
(matching the legacy "Strategy Instrument" panel). Symbol assignment itself happens via
the Deploy dialog on the Strategies page, or `PATCH /api/strategies/{id}/symbol`.

## Business rules

- Changing a symbol on a 15m-high-break strategy forces the `15m` timeframe.
- Changing symbol/timeframe resets per-strategy engine state (Phase 2).

## API

| Method | Path | Purpose |
| --- | --- | --- |
| PATCH | `/api/strategies/{id}/symbol` | assign/replace instrument |
| POST | `/api/strategies/{id}/start` · `/stop` | ON / OFF |

> Full broker **symbol search** (type "RELIANCE", "NIFTY 23500 CE") and the symbol
> master land in **Phase 2** (Symbols screen). For now, paste the broker symbol in the
> Deploy dialog.

## Code

- UI: [`frontend/src/features/instruments/InstrumentsPage.tsx`](../../frontend/src/features/instruments/InstrumentsPage.tsx)
