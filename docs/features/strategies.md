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

## Unified rule editor (Builder == Configure)

Both **Build Strategy** and **Configure** open as an **inline panel on the same page**
(expanding below the tables with a smooth scroll, not a modal pop-up), so the dense
form has full width and the page context stays visible. Clicking the same Configure
button (or "Close Builder") collapses the panel. They render the *same* rule sections
from one shared component (`StrategyForm.tsx`) — identical headings and field groupings.
Every parameter (Stop Loss, Trailing Stop Loss, each Target, Profit Lock) is a single
**RuleBox** with:

- a **Mode** dropdown (the structural option),
- a **Value** input,
- a **Percent / Fixed** basis toggle,
- a **value + Unit** timeframe (`SEC / MIN / DAILY / WEEKLY / MONTHLY`),
- a per-parameter **Round-Off** toggle (Apply Price Rounding),
- and an **ON / OFF** switch for Trailing Stop Loss and Trailing Target.

Sections: **Execution** (timeframe value+unit, capital, **Paper/Live** execution mode,
global price rounding), **Entry conditions** (builder only — 1–10 conditions, each with
source/indicator/field/operator/value and its own value+unit timeframe; no fractal-bars
field), **Stop Loss**, **Trailing Stop Loss** (ON/OFF; options mirror Stop Loss exactly),
**Targets** (multiple rows via **Add**), **Trailing Target** (ON/OFF), **Profit Lock**.

Mode catalog (`GET /strategy-builder/catalog`):

- **Stop Loss / Trailing** (identical): Percent, Fixed, Buying Candle Low, Previous
  Fractal Low, Swing Low, **WF High Candle Low**, Every Candle Low, Previous Candle Low,
  Previous N-Candle Low.
- **Target**: Percent, Fixed, **Previous Fractal High**, **Previous Swing High**.
- **Profit Lock**: Fixed, Percent, **Recent Swing Low**.
- **Indicators** include volume-based ones: **Volume**, **OBV**, **Volume MA** (plus RSI,
  Williams Fractal, SMA, EMA, MACD, Bollinger, Supertrend, ATR, VWAP).
- **Exchanges**: ALL / NSE / BSE / **MCX**.

### Storage — all at the DB level

Both dialogs post the full structured rule set to `PATCH /strategies/{id}/advanced-config`
(Configure) or `POST /strategy-builder` (Builder). The entire payload is stored in the
`strategies.config` **JSONB column** (no config files). The service derives the flat keys
the audited engines read (`initial_sl_mode/value`, `target_mode/value`, `trailing_sl_*`,
`profit_lock_*`, plus the legacy aliases) from the structured boxes, so SMA_1/SMA_2 keep
executing unchanged. Structural target/profit-lock modes and builder strategies are
stored for the (not-yet-attached) indicator compiler.

### Paper vs Live execution

Every deployment has an execution **mode** — selectable both from the Mode badge in the
deployments table and the **Execution mode** field in Configure/Builder. **Paper** runs
through the live paper engine. **Live** order placement is credential-gated: it requires
broker credentials *and* the master-live switch on the Risk screen; otherwise live orders
are rejected (paper remains fully functional). Mode can only change while stopped.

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
