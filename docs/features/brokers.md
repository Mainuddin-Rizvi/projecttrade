# Feature: Brokers & Users

User accounts, broker connections, and per-account P&L (`/brokers`).

## Shows

- **Accounts table** — user, broker, assigned strategy templates, connection status,
  today & overall P&L (aggregated from that account's deployment trades).
- **Broker connections** — every broker account plus the FYERS and INDstocks API
  status tiles (connected/offline, live badge).

## Accounts & credentials

Creating an account (`POST /api/accounts`) creates a user, a broker account, and clones
the chosen strategy template onto it. Broker secrets (API key/secret, TOTP, etc.) are
**encrypted at rest** (Fernet, `app/core/security.py`) in `broker_accounts.encrypted_credentials`
and are never returned by the API.

Supported brokers come from the **broker registry** (`app/brokers/registry.py`):
`paper`, `fyers`, `shoonya`, `indstocks`. Adding a broker = add an adapter + register it.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/users` | users |
| GET | `/api/brokers` | broker accounts + FYERS/INDstocks status |
| GET | `/api/account-metrics` | per-account P&L |
| POST | `/api/accounts` | create user + account (clones a strategy) |
| GET | `/api/indstocks/status` | INDstocks readiness |

## Notes

Live FYERS/Shoonya order placement and INDstocks H-Level/OI are **credential-gated**
(Phase 2 wires the FYERS feed/reconnect). Paper accounts are fully functional now.

## Code

- Service: [`backend/app/services/account_service.py`](../../backend/app/services/account_service.py)
- UI: [`frontend/src/features/brokers/BrokersPage.tsx`](../../frontend/src/features/brokers/BrokersPage.tsx)
