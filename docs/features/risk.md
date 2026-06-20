# Feature: Risk

Master controls that gate **all** order execution (`/risk`). Stored as a single
`risk_limits` row.

## Controls

- **Master Kill Switch** — when ON, every order (paper and live) is rejected
  immediately by `risk.manager.check_order`. The card turns red and the dashboard
  shows a warning badge.
- **Master Live Trading** — must be ON for any `LIVE` order; live is *additionally*
  gated by configured broker credentials.
- **Limits** — max daily loss (₹), max trades/day, max order qty.

## Enforcement

`check_order(request, limits, kill_switch)` (pure, in `app/risk/manager.py`) is called
by the execution engine before any fill:

1. kill switch ON → reject
2. LIVE without master-live → reject
3. qty ≤ 0 → reject
4. qty > max_order_qty → reject

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/risk` | current limits + kill switch |
| POST | `/api/risk/kill-switch?enabled=true\|false` | toggle kill switch |
| PATCH | `/api/risk` | update limits / master-live |

## Code

- Service: [`backend/app/services/risk_service.py`](../../backend/app/services/risk_service.py)
- Enforcement: [`backend/app/risk/manager.py`](../../backend/app/risk/manager.py)
- UI: [`frontend/src/features/risk/RiskPage.tsx`](../../frontend/src/features/risk/RiskPage.tsx)
