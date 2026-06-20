#!/usr/bin/env bash
set -euo pipefail

echo "[entrypoint] Waiting for PostgreSQL at ${POSTGRES_HOST:-postgres}:${POSTGRES_PORT:-5432}..."
python - <<'PY'
import os, time, sys
import psycopg2
host = os.getenv("POSTGRES_HOST", "postgres")
port = int(os.getenv("POSTGRES_PORT", "5432"))
db = os.getenv("POSTGRES_DB", "sma_trading")
user = os.getenv("POSTGRES_USER", "sma")
pwd = os.getenv("POSTGRES_PASSWORD", "sma_password")
for attempt in range(60):
    try:
        psycopg2.connect(host=host, port=port, dbname=db, user=user, password=pwd).close()
        print("[entrypoint] PostgreSQL is ready.")
        sys.exit(0)
    except Exception as exc:
        print(f"[entrypoint] DB not ready ({attempt+1}/60): {exc}")
        time.sleep(1)
print("[entrypoint] PostgreSQL did not become ready in time.", file=sys.stderr)
sys.exit(1)
PY

echo "[entrypoint] Running database migrations..."
alembic upgrade head

if [ "${IMPORT_LEGACY_ON_START:-false}" = "true" ]; then
  echo "[entrypoint] Importing legacy JSON data (IMPORT_LEGACY_ON_START=true)..."
  python -m scripts.import_legacy_json || echo "[entrypoint] Legacy import skipped/failed (non-fatal)."
fi

echo "[entrypoint] Starting API server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 ${UVICORN_RELOAD:+--reload}
