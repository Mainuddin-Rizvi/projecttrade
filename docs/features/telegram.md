# Feature: Telegram Trade Bridge

Reads free-form trade commands from a Telegram channel and turns supported ones into
**paper** actions (`/telegram`). Paper-only by default, with a market-session guard.

## Command parser (the testable core)

`parse_trade_command` (ported verbatim) classifies a message into a structured action:

| Action | Example |
| --- | --- |
| `ENTRY` | `Buy CE 23500 at CMP SL 48 Target 55/56` |
| `SETUP` (pending) | `PE 23200 near 81 SL 81` |
| `EXIT` | `Exit all` |
| `PARTIAL_EXIT` | `Book Profit 50%` · `…Double Paisa Nikalo…` |
| `UPDATE_SL` / `UPDATE_SL_COST[_TARGETS]` | `Shift SL at cost` · `TSL 90` |
| `UPDATE_TARGETS` | `1st Target 102-105` |
| `TRAIL_BY` | `Trail SL by 5` |
| `UNRECOGNIZED` | free-form chatter → ignored |

It extracts option type/strike/underlying, entry hints (near/below/above/range),
SL (price/percent/points), targets, "SAME SL", "CMP", etc. Covered by
`tests/test_telegram_parser.py` using the documented channel examples.

## UI

- **Setup**: channel username, capital, and toggles (Monitor channel / Auto execute
  paper / Exit full qty at first target). Saved to the `telegram_config` row.
- **Test a command**: type any message → see the parsed JSON and a log entry, without
  sending or executing.
- **Command Log**: time, message, action, status, detail; **CSV** export and **Clear**.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/telegram/status` | config + bot/telethon readiness + market-open + log count |
| GET | `/telegram/history?limit=` | recent log rows |
| PUT | `/telegram/config` | update setup |
| POST | `/telegram/test-command` | parse + log (no send/execute) |
| POST | `/telegram/send-command` · `/telegram/quick-exit` | credential-gated send / paper quick-exit |
| DELETE | `/telegram/logs` · `/telegram/logs/{id}` | clear / delete |
| GET | `/telegram/logs.csv` · `/telegram/trades.csv` | exports |
| GET | `/telegram/archive/status` | Telethon archive/monitor readiness |

## Credential-gated parts

- **Sending** to the channel needs `TELEGRAM_BOT_TOKEN`.
- **Channel history import** and the **member monitor** need `TELEGRAM_API_ID` /
  `TELEGRAM_API_HASH` (Telethon login). These endpoints report readiness instead of
  failing. Parsing, config, logging and CSV work without any credentials.

## Code

- Parser: [`backend/app/integrations/telegram_parser.py`](../../backend/app/integrations/telegram_parser.py)
- Service: [`backend/app/services/telegram_service.py`](../../backend/app/services/telegram_service.py)
- Router: [`backend/app/api/telegram.py`](../../backend/app/api/telegram.py)
- UI: [`frontend/src/features/telegram/TelegramPage.tsx`](../../frontend/src/features/telegram/TelegramPage.tsx)
