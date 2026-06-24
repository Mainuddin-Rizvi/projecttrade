# Commands Reference

Every command category used to build, test, run, and expose this project — organized
as a runbook. Each section explains **what the command does** and **when you'd reach
for it**, not just the syntax, so this also works as a learning reference.

Run everything from the `sma-platform/` directory unless noted otherwise.

---

## 1. First-time setup

```bash
cp .env.example .env          # copy the config template; edit values if needed
docker compose up -d --build  # build images + start postgres, backend, frontend
```

`--build` forces Docker to rebuild images from the Dockerfiles (needed the first time,
or after changing `requirements.txt`/`package.json`/source code that's baked into the
image). Without `--build`, Compose reuses existing images if present.

```bash
docker compose ps --format 'table {{.Name}}\t{{.Status}}\t{{.Ports}}'
```
Shows whether each container is `Up`/`healthy`. The backend has a Docker
`HEALTHCHECK` (curl against `/api/health`), so "healthy" means the API is actually
responding, not just that the process started.

---

## 2. Docker Compose — day-to-day

| Command | What it does | When to use it |
| --- | --- | --- |
| `docker compose up -d` | Start all services in the background | Normal daily start |
| `docker compose down` | Stop and remove containers (data **persists** in named volumes) | Shutting down for the day |
| `docker compose down -v` | Stop *and delete* the data volumes | ⚠️ Only for a full reset — this deletes the Postgres database |
| `docker compose logs -f backend` | Stream live logs from one service | Debugging — watch requests arrive in real time |
| `docker compose restart backend` | Restart one service without rebuilding | After an env var change in `.env` |
| `docker compose exec backend bash` | Open a shell *inside* the running backend container | Inspecting files, running one-off Python |
| `docker compose exec -T backend pytest -q` | Run the backend test suite inside the container | Verifying a change before committing |
| `docker compose exec backend alembic upgrade head` | Apply any pending DB migrations | After pulling code with new migrations |
| `docker compose up -d --build <service>` | Rebuild & restart just one service (e.g. `frontend`) | Faster iteration than rebuilding everything |

---

## 3. Database (PostgreSQL) inspection

```bash
docker exec sma_postgres psql -U sma -d sma_trading -c "\dt"
```
Lists all tables. `\dt` is a `psql` *meta-command* (not SQL) — these all start with a
backslash and are how you explore a Postgres database interactively.

```bash
docker exec sma_postgres psql -U sma -d sma_trading -tA -c \
  "SELECT 'strategies='||count(*) FROM strategies UNION ALL SELECT 'trades='||count(*) FROM trades;"
```
`-tA` = tuples-only, unaligned output (clean for scripting). This pattern — counting
rows across several tables in one query — is how we verified data survived each
migration phase without opening a full SQL client.

```bash
docker exec sma_postgres pg_isready -U sma -d sma_trading
```
Returns exit code 0 if Postgres is accepting connections — this is literally what the
Compose healthcheck runs.

```bash
docker compose exec postgres pg_dump -U sma sma_trading > backup_$(date +%F).sql
cat backup.sql | docker compose exec -T postgres psql -U sma -d sma_trading   # restore
```
Backup / restore. `pg_dump` produces a plain-SQL file you can version or archive;
piping it back into `psql` replays every statement.

---

## 4. Database migrations (Alembic)

```bash
cd backend
alembic revision --autogenerate -m "describe the change"
```
Compares your SQLAlchemy models (`app/db/models.py`) against the *live* database
schema and writes a new file in `alembic/versions/` containing the SQL diff
(`CREATE TABLE`, `ADD COLUMN`, etc.). You always review the generated file before
applying it — autogenerate is a helpful diff tool, not a guarantee of correctness.

```bash
alembic upgrade head      # apply all pending migrations
alembic downgrade -1      # undo the most recent migration
alembic history           # list all migrations in order
```

In this project, migrations run automatically on backend container startup (see
`backend/entrypoint.sh`), so you usually only run these manually when developing
*outside* Docker.

---

## 5. Backend — local Python environment (no Docker)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
Creates an isolated Python environment so this project's exact dependency versions
don't conflict with anything else on your machine.

```bash
export POSTGRES_HOST=localhost POSTGRES_PASSWORD=sma_password \
       POSTGRES_USER=sma POSTGRES_DB=sma_trading DATA_DIR=/tmp/sma_data
uvicorn app.main:app --reload --port 8000
```
Runs the API directly on the host (against Postgres still running in Docker via
`docker compose up -d postgres`). `--reload` restarts the server automatically when
you edit a `.py` file — used constantly during development.

```bash
pytest -q                          # run the whole suite, quiet output
pytest tests/test_backtest_engine.py -v   # one file, verbose
pytest -k "telegram"               # only tests whose name matches "telegram"
```
The test suite is split so pure-logic tests (strategy math, the Telegram parser) run
with **no database at all**, while API-level tests auto-skip if Postgres isn't
reachable (`pytestmark = pytest.mark.skipif(not _db_available(), ...)`). This is why
the same suite works both in CI-style environments and against the live stack.

```bash
python -c "from app.main import app; print(len(app.routes))"
```
A fast sanity check used after adding new routers — if there's a circular import or a
typo in `main.py`, this fails immediately without needing to start a whole server.

---

## 6. Frontend — local Node environment

```bash
cd frontend
npm install
echo "VITE_API_BASE_URL=http://localhost:8000/api" > .env.local
npm run dev          # Vite dev server, http://localhost:5173, hot-reload
```

```bash
npm run typecheck    # tsc --noEmit — type-check without producing output files
npm run build         # production build → dist/ (what nginx serves in Docker)
npm test              # vitest run — the frontend test suite
```

`typecheck` was run after *every* frontend change in this project before building —
catching type errors here is instant, whereas catching them only at runtime in the
browser is slow and easy to miss.

---

## 7. Verifying the running stack (curl-based smoke tests)

These are the patterns used throughout the build to confirm something actually works,
not just that it compiles:

```bash
curl -s http://localhost:8000/api/health
# {"status":"ok","database":{"connected":true}}
```

```bash
curl -s http://localhost:8080/api/strategies | python3 -c \
  "import sys,json; print(len(json.load(sys.stdin)), 'strategies')"
```
Hitting the API **through the frontend's port (8080)**, not the backend's (8000), is
deliberate — it proves the nginx reverse-proxy path the real browser uses actually
works, not just that the backend works in isolation.

```bash
curl -s -o /dev/null -w "HTTP %{http_code}\n" http://localhost:8080/
```
`-o /dev/null` discards the body, `-w` prints just the status code — the standard
one-liner for "is this URL alive" checks.

```bash
curl -s -X POST http://localhost:8000/api/telegram/test-command \
  -H 'Content-Type: application/json' -d '{"text":"Book Profit 50%"}'
```
POSTing JSON with `-d` + `-H` — used to exercise every write endpoint during manual
verification.

---

## 8. Git

```bash
git init -q
git config user.email "you@example.com"
git config user.name "Your Name"
```
One-time repo setup (only needed once — already done for this project).

```bash
git add -A
git status --short            # review what's staged before committing
git commit -m "$(cat <<'EOF'
Short summary line

Longer explanation of why, not just what.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```
Using a heredoc (`$(cat <<'EOF' ... EOF)`) for the commit message lets it span
multiple lines safely (no shell-escaping surprises with quotes inside the message).
This project used **one commit per migration phase**, so `git log --oneline` itself
reads as a build history.

```bash
git log --oneline             # compact history
git ls-files | cut -d/ -f1 | sort | uniq -c   # sanity-check what's actually tracked
```
The second command was used to confirm `node_modules/`, `.venv/`, and the Postgres
data directory were correctly excluded by `.gitignore` before the first commit.

---

## 9. Exposing the app publicly (Cloudflare Tunnel)

**Quickest path — one script does all of this for you:**

```bash
./scripts/go-live.sh
```

Installs `cloudflared` if missing, starts/heals the Docker stack, kills any stale
tunnel, starts a fresh one, waits for the URL, verifies it's reachable, prints it, and
saves it to `LIVE_URL.txt`. Safe to re-run any time the link dies (laptop sleep,
network drop, etc.) — see [operations.md](operations.md#going-live-publicly-free-from-this-laptop)
for the full explanation. The manual steps it automates are below, useful if you want
to understand or customize the flow.

```bash
curl -fsSL -o ~/.local/bin/cloudflared \
  https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64
chmod +x ~/.local/bin/cloudflared
```
Downloads the `cloudflared` binary directly (no `sudo`/package manager needed) into a
user-writable directory already on `PATH`.

```bash
cloudflared tunnel --url http://localhost:8080 --protocol http2
```
Starts a **quick tunnel** — no Cloudflare account required. It prints a random
`https://<words>.trycloudflare.com` URL that forwards to `localhost:8080`.

- `--url` — the local address to expose (point this at the **frontend's** port, not
  the backend's, so the browser still gets the same-origin `/api` proxy).
- `--protocol http2` — forces TCP/HTTP2 instead of the default QUIC/UDP. This mattered
  in practice: QUIC repeatedly failed to establish ("context canceled") on a network
  that restricts UDP, while HTTP2 connected immediately. If a quick tunnel won't
  connect, this is the first thing to try.

This is a foreground-style process — when you close the terminal it started in, the
tunnel dies. For anything longer-lived, run it under a process manager, `systemd`, or
keep it in a dedicated terminal/background job.

---

## 10. Quick troubleshooting lookup

| Symptom | Command to investigate |
| --- | --- |
| "Is the backend even up?" | `docker compose ps` then `curl http://localhost:8000/api/health` |
| "Is data actually in the DB?" | `docker exec sma_postgres psql -U sma -d sma_trading -c "SELECT count(*) FROM trades;"` |
| "Why did my last request fail?" | `docker compose logs --tail=50 backend` |
| "Did my frontend change actually build?" | `npm run build` (watch for the `✓ built in Xs` line) |
| "Is the public tunnel still alive?" | `pgrep -af cloudflared` then re-check the tunnel's printed URL with `curl` |
| "Did my migration apply?" | `docker exec sma_postgres psql -U sma -d sma_trading -c "SELECT * FROM alembic_version;"` |
