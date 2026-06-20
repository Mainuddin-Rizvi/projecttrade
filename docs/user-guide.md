# User Guide

How to use each screen. Open the dashboard at **http://localhost:8080**. Navigate with
the left **sidebar**; toggle dark/light with the sun/moon button; the sidebar footer
shows a live API + DB status dot.

## Dashboard
Your daily overview: today's and cumulative P&L, how many deployments are running,
total trades, a performance-by-deployment table, and the latest trades. A red **Kill
switch ON** badge appears if execution is halted.

## Strategies
1. **Templates** (top): the reusable SMA_1 / SMA_2 rule sets. Click **Deploy** to
   attach a template to an instrument.
2. In the **Deploy** dialog enter the broker symbol (e.g. `NSE:NIFTY2661623500CE`) and,
   optionally, instrument name / expiry / strike / CE-PE. Click **Deploy**.
3. The new row appears under **Deployments**. There you can:
   - **▶ Start / ■ Stop** the strategy (paper by default).
   - Click the **Paper/Live** badge to switch mode (stop it first).
   - **⚙ Configure** SL / TSL / target / profit-lock, timeframe and capital.
   - **🗑 Delete** — a toast lets you **Undo** immediately.
   - Hover the name to see its creation date.

## Instruments
The per-instrument view of everything deployed: symbol, expiry, strike/type, the
strategy running it, and an **ON/OFF** toggle.

## Trade Log
Every executed trade with net P&L (green/red), charges and exit reason. **Download CSV**
for the full history.

## Brokers & Users
Accounts with their broker, assigned strategies, connection status and P&L; plus broker
connection tiles (FYERS/INDstocks status). Broker secrets are stored encrypted.

## Risk
- **Kill switch** — flip to instantly block all orders.
- **Master live trading** + **limits** (max daily loss, trades/day, order qty). Save.

## Scheduler
Set the IST market window and whether paper trading auto-starts/stops. A badge shows if
the market is currently open.

## Screens arriving later
**Telegram Bridge, Backtest, Audit & Reports, Symbols, Mini-Trader** appear in the
sidebar with a "Lands in Phase N" badge and a description of what they'll contain.
