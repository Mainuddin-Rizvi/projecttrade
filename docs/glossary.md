# Glossary

Trading and platform terms used across the app and docs.

| Term | Meaning |
| --- | --- |
| **Paper trading** | Simulated execution using the live broker feed — no real orders, no real money. The platform default. |
| **Live trading** | Real orders via a broker API. Credential-gated + master-live switch + kill switch. |
| **SMA_1 / C15_H** | Strategy: breakout above the previous **completed 15-minute** candle high. |
| **SMA_2 / WF_H** | Strategy: breakout above the latest **confirmed Williams Fractal** swing high. |
| **Williams Fractal** | A swing point confirmed when a candle's high (or low) is the extreme of a window of `2N+1` bars (default N=2). |
| **SL (Stop Loss)** | Price at which a losing position is exited. |
| **TSL (Trailing SL)** | A stop that ratchets up as price moves favourably; never moves down. |
| **Target** | Profit price at which target logic / profit-lock activates. |
| **Profit lock** | After target is hit, a lock level that steps up with further favourable moves to protect gains. |
| **Capital ladder** | The selectable capital values (10k, 20k, 50k, 1L, 2L, 5L, 10L, 50L, 1Cr). |
| **Template vs Deployment** | A *template* is a reusable strategy definition (no symbol); a *deployment* is a template applied to a specific instrument. |
| **Instrument** | A tradable contract: symbol + (for options) expiry, strike, and CE/PE type. |
| **CE / PE** | Call option (CE) / Put option (PE). |
| **OTM** | Out of the money. |
| **Kill switch** | Master stop that blocks all order placement immediately. |
| **Backtest** | Replaying historical candles through a strategy to estimate performance. |
| **Audit** | Reconciliation comparing stored/dashboard P&L against P&L recomputed from broker candles. |
| **Candle / OHLC** | A time bucket's Open, High, Low, Close (and volume). |
| **Tick** | A single price update from the broker feed. |
| **Mini-Trader** | A floating command/live-trade overlay for quick actions (CSL/BFP/EA). |
| **CSL / BFP / EA** | Mini-Trader actions: SL-at-Cost / Book-50%-Profit / Exit-All. |
| **FYERS / Shoonya / INDstocks** | Indian brokers / data providers. FYERS is the primary feed; INDstocks is data-only (H-Level, OI). |
| **₹ (INR)** | Indian Rupee. P&L is reported in INR. |
| **1Cr / 1L** | 1 Crore = 10,000,000 · 1 Lakh = 100,000. |
