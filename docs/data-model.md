# Data Model

PostgreSQL replaces the legacy flat-JSON files. The ORM models live in
[`backend/app/db/models.py`](../backend/app/db/models.py); the schema is created and versioned with
Alembic. String ids from the legacy data are reused so references survive the migration.

## Entity overview

```
users ──< broker_accounts          (one user has many broker accounts)
users ──< strategies               (user_id reference; templates + deployments)
strategies (is_template / template_id self-reference: deployments point to a template)
trades        (strategy_id, user_id references)
positions     (open positions)
risk_limits        (single row: limits + kill switch)
scheduler_config   (single row: market-session auto start/stop)
telegram_config    (single row) ──< telegram_logs
backtests          (one row per run; full result JSONB)
deleted_strategy_snapshots   (undo buffer for Ctrl+Z delete)
symbols_cache      (broker symbol master for fast search)
```

## Table dictionary

### `users`
| Column | Type | Notes |
| --- | --- | --- |
| id | varchar PK | reused legacy id (e.g. `operator`) |
| name, mobile, email | varchar | |
| active | bool | |
| created_at | timestamptz | |

### `broker_accounts`
| Column | Type | Notes |
| --- | --- | --- |
| id | varchar PK | e.g. `paper-fyers` |
| user_id | FK → users | cascade delete |
| broker | varchar | `paper` / `fyers` / `shoonya` / `indstocks` |
| display_name | varchar | |
| paper_enabled, live_enabled, connected, credentials_configured | bool | |
| connection_note | text | |
| encrypted_credentials | text | Fernet-encrypted blob; **never** returned by the API |

### `strategies`
| Column | Type | Notes |
| --- | --- | --- |
| id | varchar PK | |
| user_id | varchar | |
| name, strategy_type, broker_account_id, symbol, timeframe | varchar | |
| mode | varchar | `PAPER` / `LIVE` / `OFF` / `DRY_RUN` |
| status | varchar | `STOPPED` / `RUNNING` / `PAUSED` |
| capital | float | |
| config | **JSONB** | SL/TSL/target/profit-lock + instrument fields (lossless) |
| is_template | bool | template vs deployment |
| template_id | varchar | deployments reference their template |
| created_at | timestamptz | |

### `trades`
Entry/exit time & price, qty, gross/net pnl, charges, exit_reason, mode. Indexed on `strategy_id`.

### `positions`
Open positions: qty, avg_price, mode, opened_at.

### `risk_limits` (singleton, id=1)
`master_live_enabled`, `max_daily_loss`, `max_trades_per_day`, `max_order_qty`, `kill_switch`.

### `scheduler_config` (singleton, id=1)
`enabled`, `start_time`, `stop_time`, `weekdays_only`, `auto_start_paper`, `auto_stop_paper`.

### `telegram_config` (singleton, id=1) + `telegram_logs`
Config holds channel/strategy/capital/auto-execute/exit-on-first-target + `extra` JSONB (offsets).
Each log row stores the full legacy command record as JSONB `payload` so every column the UI/CSV
expects is preserved.

### `backtests`
One row per run; `result` JSONB holds the complete summary + trades (matches the engine output).

### `deleted_strategy_snapshots`
`token` PK + `strategies` JSONB list — powers undo of strategy deletion (Ctrl+Z).

### `symbols_cache`
Cached broker symbol-master rows (`broker`, `symbol`, `name`, `segment`, `payload` JSONB) for fast
search; unique on `(broker, symbol)`.

## JSON → Postgres mapping

| Legacy file | Target table(s) | Notes |
| --- | --- | --- |
| `strategies.json` | `users`, `broker_accounts`, `strategies` | referenced users/accounts auto-created |
| `paper_trades.json` | `trades` | status never imported as running |
| `scheduler.json` | `scheduler_config` (row 1) | |
| `telegram_config.json` | `telegram_config` (row 1) | `_`-prefixed keys → `extra` |
| `telegram_commands.json` | `telegram_logs` | full row kept in `payload` |
| `accounts.json` / `broker_credentials.json` | `broker_accounts` (+ encrypted blob) | if present |

The importer ([`scripts/import_legacy_json.py`](../backend/scripts/import_legacy_json.py)) is
idempotent — re-running skips rows that already exist.

## Migrations

```bash
# create a new migration after changing models
docker compose exec backend alembic revision --autogenerate -m "describe change"
# apply
docker compose exec backend alembic upgrade head
```

Migrations also run automatically on backend startup (see `entrypoint.sh`).
