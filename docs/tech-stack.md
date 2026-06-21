# Tech Stack — What, Why, and How It's Used

A learning-oriented tour of every technology in this project: what it is, why it was
chosen here, where it lives in the codebase, and the request/data flow it participates
in. Read [architecture.md](architecture.md) first for the system shape; this doc goes
one level deeper into *each individual tool*.

---

## 1. The big picture: how a request flows through the stack

```
Browser (you)
   │  GET https://<tunnel>.trycloudflare.com/strategies
   ▼
Cloudflare edge  ──(quick tunnel, no port-forwarding)──▶  cloudflared on your laptop
   ▼
nginx (frontend container, port 8080)
   ├─ serves the built React app for any non-/api path (SPA fallback)
   └─ /api/*  → reverse-proxied to the backend container (same-origin, no CORS)
                 ▼
        FastAPI (backend container, port 8000)
           ├─ router  (app/api/*.py)        — parses & validates the HTTP request
           ├─ service (app/services/*.py)   — business rules (e.g. "can't start a template")
           ├─ repository (app/db/repositories.py) — maps domain objects ↔ ORM rows
           └─ SQLAlchemy ──▶ PostgreSQL (postgres container, port 5432)
                                  ▲
                    psycopg2 driver speaks the Postgres wire protocol
```

Two more flows worth knowing:

- **Build-time flow (frontend):** TypeScript/JSX source → Vite bundles & minifies →
  static HTML/CSS/JS → copied into an nginx image → served as plain files. The browser
  never runs TypeScript; it only ever sees the compiled JS bundle.
- **Schema-change flow (backend):** you edit a SQLAlchemy model in `app/db/models.py` →
  `alembic revision --autogenerate` diffs the models against the live DB and writes a
  migration file → `alembic upgrade head` applies it. Postgres itself never sees Python;
  it only sees the SQL Alembic generates.

---

## 2. Backend stack

| Tool | What it is | Why we used it here | Where |
| --- | --- | --- | --- |
| **Python 3.12** | General-purpose language | The legacy system was Python; reusing it let us port the trading-logic engines **verbatim** instead of rewriting/re-verifying them in another language. | `backend/app/` |
| **FastAPI** | Async Python web framework | Generates OpenAPI docs automatically (`/docs`), validates requests via Pydantic type hints, and is fast enough for a real-time trading dashboard. | `app/main.py`, `app/api/*.py` |
| **Uvicorn** | ASGI server | The actual process that listens on a socket and runs the FastAPI app; FastAPI itself is just a framework, not a server. | `entrypoint.sh` (`uvicorn app.main:app`) |
| **Pydantic v2** | Data validation via Python type hints | Every API request/response and every strategy config field is a Pydantic model — invalid input (e.g. negative capital) is rejected before it reaches business logic. | `app/domain/schemas.py` |
| **pydantic-settings** | Typed environment-variable loading | Single source of truth for config (DB URL, FYERS keys, market hours). This is *why nothing is hardcoded* — every setting has one definition in `config.py` and one place to override it (`.env`). | `app/core/config.py` |
| **SQLAlchemy 2.x** | ORM (Object-Relational Mapper) | Lets Python code (`StrategyModel`, `TradeModel`, …) represent Postgres tables, so the rest of the app never writes raw SQL. | `app/db/models.py` |
| **Alembic** | Database migration tool | Tracks schema changes as versioned, reversible Python scripts instead of you manually running `ALTER TABLE` — critical once the DB has real data you can't just drop and recreate. | `backend/alembic/` |
| **psycopg2-binary** | PostgreSQL driver | The low-level library that actually speaks Postgres's network protocol; SQLAlchemy sits on top of it. | (used transitively via SQLAlchemy) |
| **PostgreSQL 16** | Relational database | Durable, transactional storage for strategies/trades/config — replacing the legacy flat JSON files, which couldn't handle concurrent writes or relational integrity. | `docker-compose.yml` (`postgres` service) |
| **cryptography (Fernet)** | Symmetric encryption | Broker API secrets (FYERS keys, TOTP, etc.) are encrypted before being stored in the DB, so a database dump alone doesn't leak credentials. | `app/core/security.py` |
| **openpyxl** | Excel file generation | Builds the multi-sheet `.xlsx` audit report (Summary / By Strategy / By Symbol / Trade Level) without needing Excel installed. | `app/services/audit_service.py` |
| **pytest** | Test framework | Runs the unit tests (pure logic, no DB needed) and the integration tests (skip automatically if Postgres isn't reachable). | `backend/tests/` |
| **httpx** (via FastAPI's `TestClient`) | HTTP client used for testing | Lets tests call API endpoints in-process (no real network call) — this is how we verified every phase without a browser. | `tests/test_*_api.py` |

### Why a layered backend (API → Service → Repository)?

This is the single most important *pattern* to learn from this codebase:

- **API layer** (`app/api/`) only knows about HTTP — it parses the request, calls a
  service, and returns the result. It does **not** contain business rules.
- **Service layer** (`app/services/`) contains the rules ("you can't start a template
  directly", "stop the strategy before changing its mode"). It knows nothing about
  HTTP status codes or FastAPI.
- **Repository layer** (`app/db/repositories.py`) is the only place that touches
  SQLAlchemy `Session` objects. It converts ORM rows into plain Pydantic domain
  objects and back.

This is *why* the legacy strategy engines (`app/strategies/`, `app/backtest/engine.py`)
could be copied in almost unchanged: they only depend on the domain models, not on
FastAPI or SQLAlchemy, so they're portable and independently testable.

---

## 3. Frontend stack

| Tool | What it is | Why we used it here | Where |
| --- | --- | --- | --- |
| **React 18** | UI library (components + state) | Component model maps naturally onto a dashboard made of repeated widgets (stat cards, tables, dialogs). | `frontend/src/` |
| **TypeScript** | Typed superset of JavaScript | Catches mistakes (e.g. passing a `string` where the API expects a `number`) at build time, before they become runtime bugs in a financial dashboard. | every `.tsx`/`.ts` file |
| **Vite** | Build tool & dev server | Near-instant hot-reload during development and a fast, optimized production bundle — much faster than older tools (Webpack) for this size of app. | `vite.config.ts` |
| **Tailwind CSS** | Utility-first CSS framework | Styling lives next to the markup (`className="flex gap-2"`) instead of in separate CSS files, which kept ~25 components consistent without a custom design system. | `tailwind.config.js`, `index.css` |
| **shadcn/ui pattern** (Radix UI primitives) | Unstyled, accessible component primitives (Dialog, Select, Switch, Label…) that *you* copy into your repo and style yourself | Gives full control over markup/behavior (we customized `Dialog` to not close on dropdown-select) while still getting correct accessibility/keyboard behavior for free. | `frontend/src/components/ui/` |
| **TanStack Query** (`@tanstack/react-query`) | Server-state library | Handles caching, refetching, and loading/error states for every API call (`useStrategies`, `useTrades`, …) so components don't manually manage `useEffect`/`fetch`/`isLoading` boilerplate. | `frontend/src/lib/queries.ts` |
| **React Router** | Client-side routing | Maps sidebar clicks to URL paths (`/strategies`, `/audit`, …) without a full page reload. | `frontend/src/app/router.tsx` |
| **Axios** | HTTP client | Used by the typed API wrapper for all backend calls; configured once with a base URL so every request is automatically same-origin (`/api`). | `frontend/src/lib/api.ts` |
| **Sonner** | Toast notifications | Surfaces success/error feedback (e.g. "Strategy started", with an "Undo" action on delete) without custom modal code. | used throughout `queries.ts` mutations |
| **lucide-react** | Icon set | Consistent icon style across the sidebar, buttons, and stat cards. | throughout `frontend/src/features/` |
| **Vitest + Testing Library** | Frontend test runner | Runs in the same Vite pipeline (no separate config) to test things like "every sidebar route exists." | `frontend/src/app/__tests__/` |

### Why this frontend architecture?

- **`lib/api.ts`** — one Axios instance, one base URL. Every other file imports this
  instead of calling `fetch` directly, so changing the API host is a one-line edit.
- **`lib/queries.ts`** — every API call is wrapped in a `useQuery`/`useMutation` hook.
  Components never call Axios directly; they call `useStrategies()` and get back
  `{ data, isLoading, error }` for free, with automatic refetching after mutations.
- **`features/<name>/`** — one folder per sidebar screen, mirroring the backend's one
  router per feature. This is the same "vertical slice" idea applied to the frontend.

---

## 4. Infrastructure & DevOps

| Tool | What it is | Why we used it here | Where |
| --- | --- | --- | --- |
| **Docker** | Container runtime | Packages the backend (Python + deps) and frontend (built JS + nginx) into reproducible images — "works on my machine" becomes "works in the container," which is the same everywhere. | `backend/Dockerfile`, `frontend/Dockerfile` |
| **Docker Compose** | Multi-container orchestration | Defines and wires up all three services (postgres, backend, frontend) with one command (`docker compose up`), including health checks and startup ordering (`depends_on: condition: service_healthy`). | `docker-compose.yml` |
| **nginx** | Web server / reverse proxy | Two jobs in this project: (1) serves the compiled React app as static files with SPA fallback, (2) reverse-proxies `/api/*` to the backend container so the browser only ever talks to one origin (this is what fixed the CORS issue). | `frontend/nginx.conf` |
| **Git** | Version control | One commit per migration phase, so the history itself documents the build order and can be bisected if something regresses. | `.git/` (see `git log`) |
| **Cloudflare Tunnel (`cloudflared`)** | Outbound-only tunnel to Cloudflare's edge | Exposes the laptop's `localhost:8080` to the public internet **without opening any inbound router ports** — the connection is always initiated from inside your network out to Cloudflare. | ran via `cloudflared tunnel --url http://localhost:8080` |

### Why Docker Compose specifically (not just "Docker")?

A single `Dockerfile` builds *one* image. This project needs *three* coordinated
services (database, API, web server) that must start in the right order and share a
network — Compose is the tool that describes "these three things together are one
application."

---

## 5. Domain-specific integrations

| Tool/API | What it is | Why / how it's used | Where |
| --- | --- | --- | --- |
| **FYERS API** | Indian stock/options broker API | Source of live market data (WebSocket ticks), historical candles (for backtests), and the public symbol-master CSVs (for search) — and, when credentials are configured, real order placement. | `app/brokers/fyers_auth.py`, `app/marketdata/fyers_live.py`, `app/marketdata/fyers_history.py`, `app/symbols/fyers_symbols.py` |
| **Telegram Bot API / Telethon** | Messaging platform API / Python client for it | The Telegram Trade Bridge reads channel messages and parses them into trade commands. Sending and channel-history import need real bot/API credentials (credential-gated in this build). | `app/integrations/telegram_parser.py`, `app/services/telegram_service.py` |

---

## 6. How to learn this stack, in order

If you're new to one or more of these tools, this is a sensible learning path using
*this project* as the example:

1. **SQLAlchemy models → Alembic migration**: open `app/db/models.py`, then the
   generated file in `backend/alembic/versions/`, to see how a Python class becomes a
   `CREATE TABLE` statement.
2. **Pydantic schema → FastAPI route → Service**: trace one endpoint, e.g.
   `POST /api/strategies/{id}/start` from `app/api/strategies.py` →
   `app/services/strategy_service.py::start()`, to see validation → business rule →
   persistence.
3. **React Query hook → component**: open `frontend/src/lib/queries.ts::useStrategies`
   and then `frontend/src/features/strategies/StrategiesPage.tsx` to see how a hook's
   `data` becomes a rendered table.
4. **Docker Compose → container logs**: run `docker compose logs -f backend` while
   clicking around the UI, to watch requests arrive in real time.
5. **nginx config → browser network tab**: open browser dev tools, watch a request to
   `/api/strategies` while reading `frontend/nginx.conf`'s `location /api/` block, to
   see the reverse-proxy in action.

See [commands-reference.md](commands-reference.md) for the exact commands to run each
of these checks yourself.
