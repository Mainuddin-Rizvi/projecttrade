# Operations

## Going live publicly (free, from this laptop)

```bash
./scripts/go-live.sh
```

One command that: installs `cloudflared` if missing, starts the Docker stack (and
waits for the backend health check + frontend to respond), stops any stale tunnel,
starts a fresh Cloudflare quick tunnel, waits for the new public URL, verifies it's
actually reachable, prints it, and saves it to `LIVE_URL.txt`.

**Re-run this any time the public link stops working** — most commonly after the
laptop sleeps/wakes or the network drops. Quick tunnels have no fixed address, so a
new URL is issued every time the tunnel restarts. If Docker Desktop itself didn't
survive the sleep (the script will say `Cannot connect to the Docker daemon`), start
it first: `systemctl --user start docker-desktop`, wait a few seconds, then re-run the
script.

This is a free quick tunnel with **no uptime guarantee** and **no built-in
authentication** — anyone with the URL has the same access as you do on the dashboard
(this app has no login wall by design; see [migration-notes.md](migration-notes.md)).
Don't share the link further than you're comfortable with. For a stable address that
survives restarts, you'd need a named Cloudflare Tunnel tied to a domain you own —
ask if you want that set up instead.

## Daily run

```bash
cd sma-platform
docker compose up -d        # start postgres + backend + frontend
docker compose ps           # check status (backend should be "healthy")
docker compose logs -f backend
docker compose down         # stop (data persists in the named volume)
```

| Service | Host port | Health |
| --- | --- | --- |
| frontend | 8080 | `GET http://localhost:8080/` |
| backend | 8000 | `GET http://localhost:8000/api/health` |
| postgres | 5432 | `pg_isready` (compose healthcheck) |

Override host ports with `BACKEND_PORT_HOST`, `FRONTEND_PORT_HOST`,
`POSTGRES_PORT_HOST` in `.env` if something else uses them.

## Database migrations

Run automatically on backend start. Manually:

```bash
docker compose exec backend alembic upgrade head
docker compose exec backend alembic revision --autogenerate -m "change"   # after model edits
```

## Backups & restore

```bash
# Backup
docker compose exec postgres pg_dump -U sma sma_trading > backup_$(date +%F).sql
# Restore (into a fresh DB)
cat backup.sql | docker compose exec -T postgres psql -U sma -d sma_trading
```

The Postgres data lives in the `sma_pgdata` volume; backend runtime files (FYERS token,
Telethon session, symbol cache) live in `sma_backend_data`.

## Re-importing legacy data

```bash
docker compose exec backend python -m scripts.import_legacy_json   # idempotent
```

## FYERS token reconnect (per account)

FYERS credentials are **account-level, stored encrypted in the database** — not in
`.env`. If a FYERS session is revoked or expires:

1. Confirm the account's client_id/secret/redirect_uri are saved (Brokers & Users →
   **edit credentials** if they need rotating).
2. Click **Connect** on that account's row → complete the FYERS login → the callback
   stores a fresh access token in the backend data volume
   (`fyers_token__<account_id>.json`).
3. Re-run any backtest/feed action for that account's strategies.

Never commit `.env`, `fyers_token__*.json`, the Telethon `*.session` file, or the
Telegram bot token (all are git-ignored).

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| Backend unhealthy | `docker compose logs backend`; confirm Postgres healthy; check `.env` DB creds |
| Frontend can't reach API | confirm `VITE_API_BASE_URL` (baked at build) and `CORS_ORIGINS` |
| Port already in use | change the `*_PORT_HOST` vars in `.env` and `docker compose up -d` |
| Migrations fail | ensure DB reachable; inspect `alembic_version` table |
| Need a clean slate | `docker compose down -v` (⚠ deletes the database volume) then `up` |

## Tests

```bash
docker compose exec backend pytest              # backend (engine, parity, lifecycle)
cd frontend && npm test                         # frontend (vitest)
```
