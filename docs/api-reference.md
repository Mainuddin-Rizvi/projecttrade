# API Reference

Base URL: `http://localhost:8000/api`. Interactive, always-current docs (OpenAPI) are
served by FastAPI at **`http://localhost:8000/docs`** (Swagger) and `/redoc`.

All paths preserve the legacy contract. Endpoints are grouped by feature router.

## Health & config

| Method | Path | Description |
| --- | --- | --- |
| GET | `/health` | API + DB status |
| GET | `/config/public` | non-secret config (capital ladder, market hours, brokers) |

## Strategies

| Method | Path |
| --- | --- |
| GET | `/strategies` |
| GET | `/strategy-template-metrics` |
| POST | `/strategies` |
| POST | `/strategies/{id}/start` · `/stop` |
| PATCH | `/strategies/{id}/name` · `/capital` · `/mode` · `/symbol` · `/config` |
| POST | `/strategies/{id}/clone` |
| POST | `/strategies/{id}/apply-template/{template_id}` |
| POST | `/strategies/{id}/unassign` |
| DELETE | `/strategies/{id}` |
| POST | `/strategies/undo-delete/{token}` |

## Trades, summary & metrics

| Method | Path |
| --- | --- |
| GET | `/trades` · `/trades.csv` |
| GET | `/summary` |
| GET | `/strategy-metrics` |
| GET | `/dashboard/live` |

## Accounts & brokers

| Method | Path |
| --- | --- |
| GET | `/users` · `/brokers` · `/account-metrics` · `/indstocks/status` |
| POST | `/accounts` |

## Risk & scheduler

| Method | Path |
| --- | --- |
| GET | `/risk` · `/scheduler` |
| POST | `/risk/kill-switch?enabled=` |
| PATCH | `/risk` · `/scheduler` |

## Error shape

Errors return FastAPI's `{"detail": "..."}` with an appropriate status code
(404 not found, 409 invalid lifecycle transition, 422 validation). The frontend
surfaces `detail` in a toast.

## Coming in later phases

FYERS auth/feed, symbols search, paper/live order placement (Phase 2); Telegram bridge
(Phase 3); backtests + audit exports (Phase 4); mini-trader (Phase 5). The sidebar shows
these screens with a "Lands in Phase N" badge until then.
