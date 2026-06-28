# Start / Restart Checklist

A copy-paste runbook for manually starting (or restarting) every service and
confirming each one is actually healthy. Run all commands from the `sma-platform/`
folder unless noted. For public exposure see [operations.md](operations.md#going-live-publicly-free-from-this-laptop);
for backups/migrations/deeper troubleshooting see [operations.md](operations.md).

## 1. Docker Desktop itself

The whole stack needs the Docker daemon running first — this is the #1 cause of
"nothing works" after a laptop sleep/reboot.

```bash
docker info >/dev/null 2>&1 && echo "Docker is running" || echo "Docker is DOWN"
```

If it's down:

```bash
systemctl --user start docker-desktop
# wait a few seconds, then re-check
docker info >/dev/null 2>&1 && echo OK
```

## 2. Start (or restart) all three services

```bash
cd sma-platform
docker compose up -d --build
```

- `--build` picks up any code changes; drop it for a plain restart if nothing changed.
- This starts **postgres → backend → frontend** in that order (backend waits for
  Postgres to report healthy via `depends_on.condition: service_healthy`).
- Safe to re-run any time — it recreates only what changed and leaves the database
  volume (`sma_pgdata`) untouched.

To restart a **single** service instead of the whole stack:

```bash
docker compose restart backend     # or: postgres / frontend
```

## 3. Verify each service is actually healthy

```bash
docker compose ps
```

Expect:

| Service | Name | Should show |
| --- | --- | --- |
| postgres | `sma_postgres` | `Up ... (healthy)` |
| backend | `sma_backend` | `Up ... (healthy)` |
| frontend | `sma_frontend` | `Up ...` (no healthcheck defined, just needs to be `Up`) |

If backend shows `(unhealthy)` or keeps restarting, check its logs (step 5) — it's
almost always Postgres not ready yet (wait ~10s and recheck) or a bad `.env` value.

Then hit each endpoint directly:

```bash
# Backend health (should return {"status":"ok", "database":{"connected":true, ...}})
curl -s http://localhost:8000/api/health | python3 -m json.tool

# Frontend (should return HTTP 200)
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8080/

# Same-origin API proxy through the frontend (should also return ok — proves nginx
# is correctly forwarding /api to the backend, not just that the backend works alone)
curl -s http://localhost:8080/api/health | python3 -m json.tool
```

## 4. Manual UI check

Open `http://localhost:8080` in a browser and confirm:

- The sidebar loads and the topbar shows **"API + DB online"**.
- **Strategies** page lists the reusable templates and any deployments.
- **Brokers & Users** page loads the accounts table (empty is fine on a fresh DB).
- Click **Build Strategy** — the builder panel should expand inline below the
  tables (not a popup) and show Stop Loss / Trailing Stop Loss / Targets / Profit
  Lock sections.

If the page loads but tables stay empty/spinning, open the browser console — a red
CORS error there means the frontend is calling the backend cross-origin instead of
through the nginx `/api` proxy (check `VITE_API_BASE_URL` was `/api` at build time).

## 5. Logs (when something's wrong)

```bash
docker compose logs -f backend     # follow backend logs
docker compose logs -f frontend    # nginx access/error logs
docker compose logs -f postgres
docker compose logs --tail 200 backend   # just the last 200 lines, no follow
```

## 6. Full stop

```bash
docker compose down          # stops everything; data persists (named volumes)
docker compose down -v       # ⚠ also DELETES the database volume — fresh start
```

## 7. One-command alternative (also exposes it publicly)

```bash
./scripts/go-live.sh
```

Does steps 1–3 above automatically, then additionally starts a free Cloudflare quick
tunnel and prints a public URL (saved to `LIVE_URL.txt`). Re-run it any time the
public link stops working (laptop sleep, tunnel dropped) — it's idempotent and safe
to run repeatedly. See [operations.md](operations.md#going-live-publicly-free-from-this-laptop)
for what it does and its limitations (no fixed address, no auth on the link).

## Quick reference

```bash
cd sma-platform
docker info >/dev/null 2>&1 || systemctl --user start docker-desktop
docker compose up -d --build
docker compose ps
curl -s http://localhost:8000/api/health
```
