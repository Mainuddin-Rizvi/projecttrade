# Feature: Market Data & Paper Execution

Phase 2 wires the live market-data path and the paper-trading engine.

## FYERS authentication (per account, credential-gated)

OAuth flow ported from the legacy app, made per-broker-account (see
[brokers.md](brokers.md)) — **there is no `.env` FYERS identity**:

1. Add/edit a FYERS broker account's client_id/secret/redirect_uri from
   **Brokers & Users** (stored encrypted in `broker_accounts`).
2. `GET /api/fyers/login?account_id=<id>` redirects to FYERS; after consent, FYERS
   calls `GET /api/fyers/callback?auth_code=…&state=acct:<id>`, which exchanges the
   code and stores that account's access token under
   `${DATA_DIR}/fyers_token__<id>.json`.
3. `GET /api/fyers/status?account_id=<id>` reports that account's token availability;
   `GET /api/fyers/accounts` reports every FYERS account at once.
4. `POST /api/fyers/reconnect-feed` re-subscribes the shared live feed.

The **Brokers & Users** screen shows a session badge + **Connect** button per account.

## Live feed (`FyersLiveFeed`)

A WebSocket manager that routes real ticks to the paper engine's `on_quote`. Market
data is **account-agnostic** — any one *connected* FYERS account's token can stream
ticks for any symbol — so this is one shared feed, not one per account; it picks
whichever connected account is available. A live connection needs (a) at least one
connected FYERS account and (b) the optional `fyers-apiv3` SDK — deliberately **not**
in the base `requirements.txt` (it pins an old `aiohttp` and pulls in unrelated AWS
packages); install it yourself in the backend container if you want real ticks:
`pip install fyers-apiv3`. Without either, it degrades gracefully and reports its
status — paper trading via the candle/simulator path still works fully.
`GET /api/paper/live-feed` exposes state. Starting a paper strategy calls
`fyers_live_feed.ensure_subscribed({symbol})`, which brings the feed up and
subscribes automatically when the prerequisites are met.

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

## Orders (real FYERS execution)

`POST /api/orders` routes through the risk manager (kill switch + `master_live_enabled`)
to a broker adapter. `PAPER`/`DRY_RUN` always go to the in-process `PaperBroker`. `LIVE`
orders are routed by the order's own `broker_account_id`: the `ExecutionEngine` looks
up that account's `broker` (e.g. `fyers`) and calls the matching adapter with that
account's own resolved credentials — there is no default/shared identity.

`FyersBroker` (`app/brokers/fyers.py`) places real orders via plain authenticated REST
calls (`app/brokers/fyers_orders.py` — no SDK needed for this part, same `urllib` style
as `fyers_history.py`):

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/orders` | place an order (`mode: PAPER\|LIVE`) |
| POST | `/api/orders/{order_id}/cancel?account_id=` | cancel a live order |
| GET | `/api/accounts/{account_id}/live-positions` | that account's real FYERS net positions |
| GET | `/api/accounts/{account_id}/live-orders` | that account's real FYERS order book |

A credential-incomplete or not-yet-logged-in account fails these with a clear message
(e.g. "Fyers access token is not available. Login to Fyers again.") rather than
silently no-op'ing. **Not built:** an automatic algo loop that decides to call
`/api/orders` for a `LIVE` strategy from live ticks — today only `PAPER` strategies are
auto-traded (by `LivePaperEngine`, simulated fills); `/api/orders` is a primitive for
manual/Mini-Trader/Telegram-triggered execution, real money, human/script-initiated.

## Code

- Auth: [`backend/app/brokers/fyers_auth.py`](../../backend/app/brokers/fyers_auth.py), per-account sessions [`app/brokers/fyers_sessions.py`](../../backend/app/brokers/fyers_sessions.py), router [`app/api/fyers.py`](../../backend/app/api/fyers.py)
- Orders: [`backend/app/brokers/fyers_orders.py`](../../backend/app/brokers/fyers_orders.py), adapter [`app/brokers/fyers.py`](../../backend/app/brokers/fyers.py), routing [`app/execution/engine.py`](../../backend/app/execution/engine.py)
- Feed: [`backend/app/marketdata/fyers_live.py`](../../backend/app/marketdata/fyers_live.py)
- Engine: [`backend/app/execution/paper_live.py`](../../backend/app/execution/paper_live.py)
- Market router: [`backend/app/api/market.py`](../../backend/app/api/market.py)
