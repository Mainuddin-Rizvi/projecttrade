# Feature: Trade Log

Every executed paper/live trade (`/trades`), with full P&L breakdown and CSV export.

## Shows

Entry/exit time (IST), symbol, qty, entry/exit price, charges, **net P&L**
(green/red), exit reason, and mode. Header shows total trade count and net P&L.
The UI renders the latest 500 rows; **Download CSV** exports the complete log.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/trades` | full trade list |
| GET | `/api/trades.csv` | CSV download (`entry_time…mode`) |

## Notes

Trades are stored in the `trades` table (indexed on `strategy_id`) and were imported
from the legacy `paper_trades.json`. New trades are written by the paper engine
(Phase 2) and the Telegram bridge (Phase 3).

## Code

- Service: [`backend/app/services/trade_service.py`](../../backend/app/services/trade_service.py)
- UI: [`frontend/src/features/trades/TradesPage.tsx`](../../frontend/src/features/trades/TradesPage.tsx)
