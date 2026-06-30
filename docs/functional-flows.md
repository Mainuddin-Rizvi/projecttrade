# Functional Flows: Assign a Strategy · Paper Test · Backtest

A practical, step-by-step guide to the three core flows — both the **UI path** and
the **API path** (the exact calls used while testing). Read top-to-bottom the first
time; the prerequisites apply to all three.

---

## 0. Prerequisites (one-time / daily)

| What | Why | Where |
|------|-----|-------|
| A **connected FYERS account** | Live ticks, history & backtests all need a broker token | Brokers & Users → **Connect** |
| **Fresh** token (daily) | FYERS access tokens **expire every morning** — re-Connect each trading day | Brokers & Users → **Connect** |
| Up-to-date **symbol master** | Validates/resolves instrument symbols (incl. MCX) | Symbols → **Refresh** |
| Valid, **non-expired** instrument | Expired option/future symbols are rejected by FYERS ("Invalid symbol") | pick from Symbol Search |

> Paper logic that uses the **candle/simulator path** (the `feed-candle` endpoints)
> needs **none** of the above — it runs fully offline. Live ticks and backtests do.

Check connection any time:
```bash
curl -s "$API/fyers/accounts" | jq          # per-account connected/credentials state
curl -s "$API/paper/live-feed" | jq         # shared tick-feed health
```
(`API=http://localhost:8000/api`)

---

## 1. Assign a strategy (template → running deployment)

A **template** (`is_template=true`) is reusable rules; a **deployment** is a template
bound to one instrument + one broker account that can actually run.

### UI
1. **Strategies** page → pick a template → **Deploy**.
2. Choose Exchange (NSE/BSE/**MCX**), search the instrument, pick it → **Deploy**.
   - Or, on **Brokers & Users**, add/edit an account and **assign one or more
     templates** to that person (clones them onto the account).
3. The new row appears under **Algo Strategy — Deployments** (status STOPPED).
4. **Configure** the deployment to set timeframe / SL / trailing / targets / mode
   (PAPER vs LIVE) — the Configure panel uses the same fieldsets as the Builder.

### API (what I ran)
```bash
# Clone template onto an MCX instrument -> returns the new deployment id
SID=$(curl -s -X POST "$API/strategies/<TEMPLATE_ID>/clone" \
       -H 'Content-Type: application/json' \
       -d '{"symbol":"MCX:SILVER26JULFUT"}' | jq -r .id)

# Configure rules (same shape the Configure UI sends)
curl -s -X PATCH "$API/strategies/$SID/advanced-config" \
  -H 'Content-Type: application/json' \
  -d '{"stop_loss":{"mode":"PERCENT","value":1,"basis":"PERCENT","round_off":false},
       "targets":[{"mode":"PERCENT","value":3,"round_off":false}]}'

# Capital & mode
curl -s -X PATCH "$API/strategies/$SID/capital" -d '{"capital":2000000}' -H 'Content-Type: application/json'
curl -s -X PATCH "$API/strategies/$SID/mode"    -d '{"mode":"PAPER"}'    -H 'Content-Type: application/json'
```
Multi-strategy per account (Brokers & Users):
```bash
curl -s -X POST "$API/accounts" -H 'Content-Type: application/json' -d '{
  "username":"Rahul","mobile":"9xxxxxxxxx","email":"r@x.com","broker":"fyers",
  "strategy_ids":["<TEMPLATE_A>","<TEMPLATE_B>"],
  "client_id":"XXXXXX-100","api_secret":"...","redirect_uri":"http://127.0.0.1:8000/api/fyers/callback"}'
curl -s -X POST "$API/accounts/<ACCOUNT_ID>/strategies" -d '{"strategy_id":"<TEMPLATE_C>"}' -H 'Content-Type: application/json'
```

---

## 2. Paper test

Two ways to drive a PAPER deployment:

### A) Live-tick paper (real market, requires connected FYERS + SDK)
1. Connect the account (fresh token).
2. Set the deployment to **PAPER** and **Start** it.
3. On start, the engine warms up history and **subscribes the symbol to the live
   feed**; incoming ticks drive entry/SL/trailing/target/exit; fills are simulated,
   trades persist to the DB and show in **Trade Log**.
```bash
curl -s -X POST "$API/strategies/$SID/start"
curl -s "$API/paper/status" | jq      # ready=true once warmed up & subscribed
curl -s "$API/paper/live-feed" | jq   # feed connected / subscribed symbols
```
> Live ticks need the `fyers-apiv3` SDK (now baked into the backend image) **and** a
> fresh token. With an expired token the feed reports `Token is expired` and no ticks
> flow — re-Connect to fix.

### B) Candle/simulator paper (deterministic, no FYERS needed)
Used for the 15m high-break strategy to prove logic exactly — this is how the MCX
scenarios were verified:
```bash
curl -s -X POST "$API/strategies/$SID/start"
# Feed one 15m candle at a time; response includes any new_trades + live status
curl -s -X POST "$API/strategies/$SID/feed-candle" -H 'Content-Type: application/json' -d '{
  "strategy_id":"'$SID'","symbol":"MCX:SILVER26JULFUT",
  "open":100100,"high":100200,"low":100000,"close":100100,"volume":0,
  "start":"2026-06-30T09:15:00+00:00","end":"2026-06-30T09:30:00+00:00"}'
# Or replay a built-in 4-candle breakout sample:
curl -s -X POST "$API/strategies/$SID/sample-15m-test"
```
Verify trades:
```bash
curl -s "$API/trades" | jq '[.[] | select(.symbol|startswith("MCX:"))]'
```

**Mechanics that govern fills** (both engines): entry on breakout of the trigger
(previous-15m-high, or Williams-fractal swing-high after a touch-below), quantity =
`capital // entry_price`, initial SL & target from the configured mode/value,
step-wise trailing SL, and profit-lock above target. On a gap **through** a stop the
fill is at the market quote, not the stop level (realistic slippage).

---

## 3. Backtest

### UI
1. **Backtest** page → pick a strategy/deployment.
2. Set **date range** (and optional symbol/capital/overrides).
3. **Run** → see summary (trades, win-rate, net P&L, return %, max DD, profit
   factor) and the per-trade table; export CSV.

### API (what I ran)
```bash
curl -s -X POST "$API/backtests" -H 'Content-Type: application/json' -d '{
  "strategy_id":"'$SID'","date_from":"2026-06-20","date_to":"2026-06-27","capital":2000000}' | jq
```
- History comes from the strategy's **own** broker account (falls back to any other
  connected FYERS account — market data is account-agnostic). With no connected
  account, or an expired token, you get a clear error telling you to reconnect.
- Resolution mirrors the legacy engine: 5-second candles for ranges ≤ 30 days, else
  1-minute, with the configured signal timeframe for entries.

---

## Common errors → fixes

| Error | Cause | Fix |
|-------|-------|-----|
| `Fyers session expired or is unauthorized` | Daily token expiry | Brokers & Users → **Connect** |
| `Invalid symbol provided` (HTTP 422) | Expired/wrong contract | Pick a current contract from Symbol Search |
| `No connected FYERS account is available` | No account connected | Connect one, then retry |
| backtest/feed returns 0 trades | Price never hit the trigger, or qty `capital // price` rounded to 0 | Check the breakout level / raise capital |
| live `paper/status` ready=false | Warm-up pending (needs history/token) | Connect FYERS; ensure a valid symbol |
