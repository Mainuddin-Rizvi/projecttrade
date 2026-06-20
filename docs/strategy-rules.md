# Strategy Rules (SMA_1 & SMA_2)

These are the exact, audited rules carried over verbatim from the original platform. The
implementation lives in [`backend/app/strategies/`](../backend/app/strategies/) and
[`backend/app/backtest/engine.py`](../backend/app/backtest/engine.py); the parity tests in
`backend/tests/` guard them.

## Shared exit management

Both strategies use the same exit logic:

- **Initial SL** — configured mode/value (audited runs used **1%**).
- **Trailing SL (TSL)** — for every configured favourable move, the stop moves up by the configured
  amount (audited: every **1 point** up → SL up **1 point**).
- **Target** — configured (audited: **15%**).
- **Profit lock** — after the target is achieved, every further configured move above the achieved
  target level moves the profit lock by the configured points (audited: every **5%** above target →
  lock up **1 point**).
- **Position sizing** — fixed capital per trade: `floor(capital / entry_price)`. Prior P&L does not
  change the next trade's quantity.

> Historical broker OHLC does not reveal whether a candle's high or low happened first, so a stop
> raised on a candle only becomes active from the **next** candle. This avoids inventing same-bar
> exits and is why the engine manages exits one candle later.

## SMA_1 — `previous_15m_high_break` (C15_H)

**Type:** previous completed 15-minute high breakout.

**Fresh entry**
- Buy above the latest **completed** 15-minute candle high.
- That buy level stays the previous completed 15-minute high until a new 15-minute candle completes.

**Re-entry after exit** — allowed only when **both** hold:
1. The exit happened (SL / TSL / TP) before the next 15-minute candle completed, and
2. at least one **fully completed 1-minute candle** has its high **below** the same buying price.

If a new 15-minute candle completes first, that becomes a fresh trigger and cancels the waiting
re-entry.

## SMA_2 — `williams_fractal_breakout` (WF_H)

**Type:** Williams Fractal swing-high breakout (`fractal_bars`, default 2 → a 5-bar window).

**Fresh entry**
- Buy above the latest **confirmed** Williams Fractal swing high.

**Re-entry after exit** — on the same active swing only if:
1. at least one fully completed 1-minute candle has its high **below** the active swing high, and
2. **no new** confirmed fractal swing high has formed before re-entry.

If a new confirmed fractal forms first, discard the old swing and use the new one for the next entry.

## Audited reference (12 June 2026, corrected)

Settings: capital ₹50,000/trade · qty `floor(capital/entry)` · SL 1% · target 15% · TSL 1pt/1pt ·
profit lock 1pt per 5% above target.

| Strategy / symbol | Trades | Net P&L |
| --- | ---: | ---: |
| SMA_1 23000PE | 10 | −₹801.93 |
| SMA_1 23500CE | 16 | +₹8,881.71 |
| SMA_2 23000PE | 22 | −₹393.05 |
| SMA_2 23500CE | 24 | +₹6,280.65 |
| **SMA_1 combined** | | **+₹8,079.78** |
| **SMA_2 combined** | | **+₹5,887.60** |
| **Combined total** | | **+₹13,967.38** |

> Reproducing these exact figures requires the original FYERS 5-second history for those contracts.
> The ported engine is byte-for-byte identical to the audited original (verbatim port + parity
> tests), so given the same input candles it produces the same numbers. The Audit & Reports screen
> (Phase 4) recomputes and reconciles these against stored trades.
