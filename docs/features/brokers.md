# Feature: Brokers & Users (multi-account)

Connect **multiple FYERS accounts — one per person** — and assign strategies to each
(`/brokers`). Each account authenticates with its **own FYERS app** (its own
client_id/secret/redirect) and keeps its **own access token**, so you can run the
platform for yourself and your friends side by side from one install.

## How multi-account works

- Each broker account stores its own credentials, **encrypted at rest** (Fernet,
  `app/core/security.py`) in `broker_accounts.encrypted_credentials` — never returned by
  the API.
- FYERS OAuth is **per account**: the login URL is built from that account's client_id
  and carries `state=acct:<account_id>`. After consent, the callback reads the state and
  saves the token to a per-account file `fyers_token__<account_id>.json`. **There is no
  app-wide default identity** — `.env` holds zero broker credentials, `account_id` is
  required on `/fyers/login`, and an account with incomplete credentials raises a clear
  "add client_id/secret/redirect_uri" error instead of silently borrowing another identity.
- Strategies carry `broker_account_id`, so each deployment runs under a specific account.
  Backtests use that account's FYERS token; a strategy with no connected broker account
  fails the backtest with a clear message rather than guessing which account to use.

## UI

- **Add Account** (inline form): person name/mobile/email, broker, the FYERS
  client-id/secret/redirect, and the strategy template to clone onto the new account.
- **Accounts table**: per-account FYERS status (Connected / Not logged in / No
  credentials), a **Connect** button that runs that account's FYERS login, **edit
  credentials**, **remove**, and overall P&L.
- The **Strategy Builder** has a "Broker account (who runs it)" selector.

Supported brokers come from the **broker registry** (`app/brokers/registry.py`):
`paper`, `fyers`, `shoonya`, `indstocks`. Adding a broker = add an adapter + register it.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/users` | users |
| GET | `/api/brokers` | broker accounts + FYERS/INDstocks status |
| GET | `/api/account-metrics` | per-account P&L |
| POST | `/api/accounts` | create user + account (clones a strategy) |
| PATCH | `/api/accounts/{id}/credentials` | update an account's encrypted credentials |
| DELETE | `/api/accounts/{id}` | remove an account (+ its deployments) |
| GET | `/api/fyers/accounts` | FYERS connection status for every FYERS account |
| GET | `/api/fyers/login?account_id=` | start FYERS OAuth for a specific account (required) |
| GET | `/api/fyers/status?account_id=` | a specific account's FYERS status (omit for shared feed health only) |
| GET | `/api/indstocks/status` | INDstocks readiness |

## Notes

Live FYERS order placement is **real** (see [market-data.md](market-data.md#orders-real-fyers-execution))
— it needs that account's own completed FYERS login + the master-live switch on Risk;
without either it fails with a clear message rather than silently doing nothing.
Shoonya order placement and INDstocks H-Level/OI remain **credential-gated stubs**
(not yet built). Paper accounts are fully functional with zero credentials. Each
person must complete their own FYERS login from the Connect button.

## Code

- Service: [`backend/app/services/account_service.py`](../../backend/app/services/account_service.py)
- UI: [`frontend/src/features/brokers/BrokersPage.tsx`](../../frontend/src/features/brokers/BrokersPage.tsx)
