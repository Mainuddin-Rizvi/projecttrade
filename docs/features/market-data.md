# Feature: Market Data & Paper Execution

Phase 2 wires the live market-data path and the paper-trading engine.

## FYERS authentication (credential-gated)

OAuth flow ported from the legacy app:

1. Set `FYERS_CLIENT_ID`, `FYERS_SECRET_KEY`, `FYERS_REDIRECT_URI` in `.env`.
2. `GET /api/fyers/login` redirects to FYERS; after consent, FYERS calls
   `GET /api/fyers/callback?auth_code=…`, which exchanges the code and stores the
   access token under `${DATA_DIR}/fyers_token.json`.
3. `GET /api/fyers/status` reports token availability + feed state.
4. `POST /api/fyers/reconnect-feed` re-subscribes the live feed.

The **Brokers & Users** screen shows session/feed badges and a **Reconnect FYERS**
button (and a "Login to FYERS" link when no token is present).

## Live feed (`FyersLiveFeed`)

A credential-gated WebSocket manager that routes ticks to the paper engine's
`on_quote`. A live connection needs a valid token **and** the optional `fyers-apiv3`
SDK; without them it degrades gracefully and reports its status — paper trading via
the candle/simulator path still works fully. `GET /api/paper/live-feed` exposes state.

## Paper execution engine (`LivePaperEngine`)

Ported verbatim from the legacy engine; only persistence changed:

- The set of running paper strategies is **registered explicitly** (the strategy
  service calls `register`/`unregister` on start/stop) instead of scanning a global.
- Completed trades and open positions are persisted to PostgreSQL via short-lived
  sessions (the engine runs on background feed threads).
- Entry/trailing-SL/profit-lock/exit logic is unchanged — same rules as the backtest.

`GET /api/paper/status` reports readiness, running strategies, tick stats and open
positions.

### Offline-testable simulator (15m high-break)

The legacy candle-feed endpoints are preserved and are fully testable without any
broker connection:

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/strategies/{id}/simulator-status` | current trigger / position |
| POST | `/api/strategies/{id}/feed-candle` | push one 15m candle, returns new trades |
| POST | `/api/strategies/{id}/sample-15m-test` | replay a built-in 4-candle sample |

Trades produced here are persisted to the `trades` table. Covered by
`tests/test_high_break_simulator.py` and `tests/test_market_api.py`.

## Orders

`POST /api/orders` routes through the risk manager (kill switch + limits) to the paper
broker; live orders require master-live + broker credentials (rejected otherwise).

## Code

- Auth: [`backend/app/brokers/fyers_auth.py`](../../backend/app/brokers/fyers_auth.py), router [`app/api/fyers.py`](../../backend/app/api/fyers.py)
- Feed: [`backend/app/marketdata/fyers_live.py`](../../backend/app/marketdata/fyers_live.py)
- Engine: [`backend/app/execution/paper_live.py`](../../backend/app/execution/paper_live.py)
- Market router: [`backend/app/api/market.py`](../../backend/app/api/market.py)
