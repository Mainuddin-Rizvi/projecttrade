# Feature: Audit & Reports

Reconciles **stored** trade P&L against **recalculated** P&L and lets you slice and
export the result (`/audit`).

## What it computes

For every trade in the `trades` table:

- `recalc_gross = (exit − entry) × qty`
- `recalc_net = recalc_gross − stored_charges`
- `pnl_difference = stored_net − recalc_net`
- `audit_result = OK` when `|difference| < 0.01`, else `MISMATCH`

Aggregated **by strategy**, **by symbol**, **combined**, and at the **trade level**.
This is the durable correctness check — it proves the stored P&L is internally
consistent with the recorded fills. On the migrated dataset it reconciles exactly
(0 mismatches).

## UI

- Summary cards: trades, stored net, recalc net, mismatches.
- Level switch: Combined (by-strategy + by-symbol) / By strategy / By symbol.
- Export buttons: **CSV** (trade-level) and **XLSX** (Summary + By Strategy + By Symbol
  + Trade Level sheets).

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/audit/summary?level=combined\|strategy\|symbol\|trade` | reconciliation |
| GET | `/audit/report.csv` | trade-level CSV |
| GET | `/audit/report.xlsx` | multi-sheet workbook (openpyxl) |

## Scope note

The legacy "FYERS 5-second modeled" audit (the source of the documented 12-Jun-2026
corrected totals, e.g. combined **+₹13,967.38**) was generated from the original 5s
history and `reports/*.json` and is not reproducible without that data. This audit
reconciles the stored trades — the part that must always hold — and groups them the
same way (strategy / symbol / combined / trade-level). Run a fresh **Backtest** for a
5s-modeled P&L on a chosen contract/range.

## Code

- Service: [`backend/app/services/audit_service.py`](../../backend/app/services/audit_service.py)
- Router: [`backend/app/api/audit.py`](../../backend/app/api/audit.py)
- UI: [`frontend/src/features/audit/AuditPage.tsx`](../../frontend/src/features/audit/AuditPage.tsx)
