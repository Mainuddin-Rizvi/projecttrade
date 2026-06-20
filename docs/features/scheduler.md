# Feature: Scheduler

Market-session automation (`/scheduler`) — auto start/stop paper trading around the
IST session. Stored as a single `scheduler_config` row.

## Settings

- **Enabled** — master toggle.
- **Start / Stop time (IST)** — session window (defaults 09:15 / 15:30).
- **Weekdays only** — skip weekends.
- **Auto start paper / Auto stop paper** — what happens at the boundaries.

The page shows a live **Market open / closed** badge and the server IST time.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/scheduler` | config + `market_open_now` + server IST time |
| PATCH | `/api/scheduler` | update (validates start < stop) |

## Notes

Phase 1 stores and serves the configuration and computes whether the market is
currently open. The actual side-effect of auto-starting/stopping running strategies
is wired with the live engine in **Phase 2**.

## Code

- Service: [`backend/app/services/scheduler_service.py`](../../backend/app/services/scheduler_service.py)
- UI: [`frontend/src/features/scheduler/SchedulerPage.tsx`](../../frontend/src/features/scheduler/SchedulerPage.tsx)
