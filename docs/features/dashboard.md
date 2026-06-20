# Feature: Dashboard

The landing screen (`/`) — a live overview composed from the summary, per-deployment
metrics, and recent trades.

## Shows

- **Stat cards:** Today P&L, Cumulative P&L, Running deployments (n/total), Trades count
  (with strategy/broker counts).
- **Strategy performance by deployment:** name, symbol, status, today & cumulative P&L.
- **Recent trades:** last 10 with symbol, qty, net P&L.
- **Header badge:** Operational, or a red **Kill switch ON** warning.

Auto-refreshes the summary every 15s (TanStack Query). Colour-codes P&L green/red.

## API

- `GET /api/summary` — counts + kill-switch/live flags.
- `GET /api/strategy-metrics` — per-deployment today/cumulative P&L.
- `GET /api/dashboard/live` — one composed payload (summary + paper status +
  account/strategy metrics + recent trades) for polling clients.

## Code

- Router: [`backend/app/api/trades.py`](../../backend/app/api/trades.py) (summary, metrics, dashboard/live)
- UI: [`frontend/src/features/dashboard/DashboardPage.tsx`](../../frontend/src/features/dashboard/DashboardPage.tsx)
