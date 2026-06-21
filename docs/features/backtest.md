# Feature: Backtest

Replay a strategy over FYERS historical candles (`/backtest`). Uses the
**verbatim-ported** backtest engine (the same one the parity tests cover), so results
match the audited behaviour given the same data.

## How it works

1. Pick a strategy, optionally override the symbol/capital, choose a date range.
2. The engine fetches signal candles at the strategy timeframe and execution candles
   at the broker's lowest available resolution — **FYERS 5-second** candles for ranges
   ≤ 30 days, otherwise 1-minute — and simulates entries/exits with the exact SL / TSL
   / target / profit-lock rules.
3. The full result (summary + per-trade rows) is persisted to the `backtests` table and
   returned. Trades are downloadable as CSV.

Result metrics: total trades, win rate, net P&L, return %, max drawdown, profit factor,
plus an `execution_accuracy` note describing the candle resolution used.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/backtests` | run (`strategy_id`, `symbol?`, `date_from`, `date_to`, `capital?`, `config_overrides`) |
| GET | `/backtests/{id}` | fetch a stored result |
| GET | `/backtests/{id}/trades.csv` | per-trade CSV |

Allowed config overrides: SL/TSL/target/profit-lock modes & values + `apply_price_rounding`.

## Credential note

Historical data requires a FYERS session (Brokers → **Reconnect FYERS**). Without a
token the run returns a clear "Fyers session expired/required" message. The engine
logic itself is validated offline by `tests/test_backtest_engine.py` and
`tests/test_backtest_parity.py`.

## Code

- Engine: [`backend/app/backtest/engine.py`](../../backend/app/backtest/engine.py)
- Service: [`backend/app/services/backtest_service.py`](../../backend/app/services/backtest_service.py)
- Router: [`backend/app/api/backtest.py`](../../backend/app/api/backtest.py)
- UI: [`frontend/src/features/backtest/BacktestPage.tsx`](../../frontend/src/features/backtest/BacktestPage.tsx)
