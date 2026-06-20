# Setup & Local Development

## Prerequisites

- **Docker** + Docker Compose v2
- (Optional, for local backend/frontend dev without containers) Python 3.12 and Node 22

## 1. One-command run (Docker)

```bash
cd sma-platform
cp .env.example .env
docker compose up --build
```

| Service | URL |
| --- | --- |
| Dashboard | http://localhost:8080 |
| API health | http://localhost:8000/api/health |
| Swagger docs | http://localhost:8000/docs |
| PostgreSQL | localhost:5432 |

Database migrations run automatically on backend startup. The demo operator + two reference
strategies are seeded when the DB is empty (toggle with `SEED_DEMO`).

## 2. Importing your existing data

The legacy snapshot is mounted read-only into the backend container at `/legacy`. To import:

- **On first boot:** set `IMPORT_LEGACY_ON_START=true` in `.env` before `docker compose up`, **or**
- **Any time:**
  ```bash
  docker compose exec backend python -m scripts.import_legacy_json
  ```

The importer is idempotent (safe to re-run). Point it elsewhere with `LEGACY_DATA_DIR`.

## 3. Environment variables

All configuration is environment-driven (see `.env.example` for the full list). Highlights:

| Variable | Purpose |
| --- | --- |
| `POSTGRES_*` / `DATABASE_URL` | Database connection |
| `CREDENTIAL_ENCRYPTION_KEY` | Fernet key encrypting broker credentials at rest |
| `SEED_DEMO`, `SEED_DEMO_USER_ID` | Demo seeding toggle and operator id |
| `MARKET_OPEN_TIME` / `MARKET_CLOSE_TIME` | Market session (IST) |
| `CAPITAL_LADDER`, `DEFAULT_CAPITAL` | UI capital selector |
| `FYERS_*` | Live FYERS credentials (blank = paper-only) |
| `TELEGRAM_*` | Telegram Trade Bridge |
| `VITE_API_BASE_URL` | API base URL baked into the frontend build |

Generate an encryption key:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## 4. Local dev without containers

**Backend** (Postgres still via Docker):

```bash
docker compose up -d postgres
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export POSTGRES_HOST=localhost
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Frontend:**

```bash
cd frontend
npm install
echo "VITE_API_BASE_URL=http://localhost:8000/api" > .env.local
npm run dev    # http://localhost:5173
```

## 5. Tests

```bash
# Backend (no DB needed for engine/parity tests)
cd backend && pip install -r requirements.txt && pytest

# Frontend
cd frontend && npm install && npm test
```

## 6. Common issues

- **Port already in use** — change the host ports via `BACKEND_PORT_HOST`, `FRONTEND_PORT_HOST`,
  `POSTGRES_PORT_HOST` in `.env`.
- **Frontend can't reach API** — confirm `VITE_API_BASE_URL` and that the backend origin is in
  `CORS_ORIGINS`.
- **FYERS token expired** — see [operations.md](operations.md) (reconnect flow).
