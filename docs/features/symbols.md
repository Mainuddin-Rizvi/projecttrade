# Feature: Symbols

Search the FYERS symbol master to find instruments to deploy (`/symbols`).

## How it works

The master is downloaded from the **public** FYERS CSV endpoints
(`https://public.fyers.in/sym_details/*.csv`) — **no login required** — and cached
under `${DATA_DIR}/symbols`. Search is in-memory with token/word matching and a
relevance sort (exact suffix, name prefix, nearest expiry first). Ported verbatim
from the legacy module.

## UI

- **Refresh master** downloads/refreshes the CSVs.
- **Search** box: type `RELIANCE`, `NIFTY 23500 CE`, `SENSEX`, … → results table with
  symbol, name, exchange, expiry, strike, CE/PE.
- The **Deploy** dialog (Strategies page) embeds the same search as an autocomplete:
  picking a result auto-fills the broker symbol, instrument name, expiry, strike and
  option type.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/symbols/status` | which master files are present + sizes |
| POST·GET | `/api/symbols/refresh` | (re)download the public FYERS CSVs |
| GET | `/api/symbols/search?q=&asset_type=&exchange=&underlying=&expiry=` | search |
| GET | `/api/symbols/stocks?exchange=` | cash-segment stocks |
| GET | `/api/symbols/index-options[/current-week]` | index option chains |
| GET | `/api/symbols/index-options/expiries?underlying=` | available expiries |

## Notes

The `symbols_cache` DB table is reserved for a future DB-backed search; the current
file-backed search matches the legacy behaviour exactly (relevance scoring is hard to
reproduce losslessly in SQL).

## Code

- Module: [`backend/app/symbols/fyers_symbols.py`](../../backend/app/symbols/fyers_symbols.py)
- Router: [`backend/app/api/symbols.py`](../../backend/app/api/symbols.py)
- UI: [`frontend/src/features/symbols/SymbolsPage.tsx`](../../frontend/src/features/symbols/SymbolsPage.tsx)
