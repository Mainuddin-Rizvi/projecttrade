# Feature: Strategies

The heart of the platform: reusable **strategy templates** and the **deployments**
(template applied to a specific instrument) that actually trade.

## Concepts

- **Template** (`is_template = true`): a reusable strategy definition with rules but
  no symbol. SMA_1 (`previous_15m_high_break`) and SMA_2 (`williams_fractal_breakout`)
  ship as templates. See [strategy-rules.md](../strategy-rules.md).
- **Deployment** (`is_template = false`, `template_id` → template): a template assigned
  to a broker instrument (e.g. `NSE:NIFTY2661623500CE`). Only deployments run.

## UI (`/strategies`)

Two tables:

1. **Reusable Strategy Templates** — name, type, capital, cumulative P&L, trades,
   today P&L, and a **Deploy** button.
2. **Algo Strategy — Deployments** — name (hover shows created date), instrument +
   timeframe, capital, mode (Paper/Live toggle), status, today & cumulative P&L, and
   controls.

**Deploy dialog** clones a template onto a symbol (+ optional instrument name,
expiry, strike, CE/PE). **Configure dialog** edits timeframe, capital, and the full
SL / TSL / target / profit-lock rule set. Deleting shows an **Undo** toast.

## Business rules (preserved from legacy)

- Templates cannot be started directly — deploy first (HTTP 409).
- A deployment needs a non-empty symbol before it can start (409).
- Duplicate running deployment (same template + symbol + user + account) is blocked (409).
- Paper/Live mode can only change while the strategy is **stopped** (409).
- Deleting a template cascades to its deployments and is undoable via a token.
- 15m-high-break deployments force the `15m` timeframe on symbol change.

## Strategy Builder (multi-condition)

The **Build Strategy** button opens a visual builder for fully custom strategies:

- **Basics**: name, symbol, capital, execution timeframe.
- **Entry conditions** (1–5, matched by ALL/ANY): each condition has its own **source**
  (INDICATOR or CANDLE), indicator (RSI, Williams Fractal, SMA, EMA, MACD, Bollinger,
  Supertrend, ATR, VWAP), field, operator (crosses/breaks/greater/less/equals), a value
  or compare-field, **and its own timeframe**.
- **Stop loss / Trailing stop**: each with a mode (the full catalog —
  POINTS/PERCENT/BUYING_CANDLE_LOW/PREVIOUS_FRACTAL_LOW/SWING_LOW/SWING_HIGH_CANDLE_LOW/
  PREVIOUS_N_CANDLE_LOW; trailing adds EVERY_CANDLE_LOW/PREVIOUS_CANDLE_LOW), value,
  **timeframe**, and candle count.
- **Target**: mode, value, trail-after-target toggle, trail-every and lock-by.
- Apply price rounding, auto-start (paper).

Built strategies are `multi_condition_builder` type. The option catalog comes from
`GET /strategy-builder/catalog`. (The indicator compiler for live execution / backtest
of builder strategies is not attached yet — same as the legacy build.)

## Advanced Configuration

The **Configure** dialog exposes the full rule set with **per-action timeframes**
(entry, stop, trailing, target, re-entry), candle counts (for the `PREVIOUS_N_CANDLE_LOW`
family), every stop/trailing mode, target trailing + profit-lock, fractal bars, price
rounding, re-entry limits, and paper costs (brokerage / charges % / slippage). It posts
to `PATCH /strategies/{id}/advanced-config`, which merges only the provided fields into
the strategy's JSONB config and keeps the built-in engines' legacy aliases in sync.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/strategy-builder/catalog` | indicators, operators, timeframes, mode catalog |
| POST | `/api/strategy-builder` | create a multi-condition strategy |
| PATCH | `/api/strategies/{id}/advanced-config` | full-coverage config merge |
| GET | `/api/strategies` | list templates + deployments |
| GET | `/api/strategy-template-metrics` | per-template cumulative/today P&L (trade-based) |
| POST | `/api/strategies` | create |
| POST | `/api/strategies/{id}/start` · `/stop` | lifecycle |
| PATCH | `/api/strategies/{id}/name` · `/capital` · `/mode` | edits |
| POST | `/api/strategies/{id}/clone` | deploy template → instrument |
| POST | `/api/strategies/{id}/apply-template/{template_id}` | re-apply rules |
| POST | `/api/strategies/{id}/unassign` | remove a deployment |
| DELETE | `/api/strategies/{id}` | delete (+ undo token) |
| POST | `/api/strategies/undo-delete/{token}` | restore |
| PATCH | `/api/strategies/{id}/symbol` · `/config` | instrument & rules |

## Code

- Service: [`backend/app/services/strategy_service.py`](../../backend/app/services/strategy_service.py)
- Router: [`backend/app/api/strategies.py`](../../backend/app/api/strategies.py)
- Engines: [`backend/app/strategies/`](../../backend/app/strategies/)
- UI: [`frontend/src/features/strategies/`](../../frontend/src/features/strategies/)

> **Note on metrics:** Phase-1 template/deployment P&L is computed directly from stored
> trades. The legacy build additionally overlaid *audited* corrections from
> `reports/*.json` for past dates; that reconciliation layer returns in **Phase 4**
> (Audit & Reports), at which point the displayed historical figures match the
> audited totals.
