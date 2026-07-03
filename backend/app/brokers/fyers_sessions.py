"""Per-account FYERS session resolution.

Bridges a broker account (DB row + encrypted credentials) to the low-level
credential-parameterized `fyers_auth` helpers, so every account authenticates with its
own FYERS app and keeps its own token. Credentials come **only** from the account's
encrypted DB row — there is no `.env` fallback identity. Reading credentials never
raises by itself; the leaf actions (`get_login_url` / `exchange_auth_code` /
`load_access_token`) raise a clear `FyersAuthError` when something actually needed is
missing, so `status()` can still report "not configured" gracefully.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.brokers import fyers_auth
from app.brokers.fyers_auth import FyersAuthError
from app.core.security import decrypt_dict
from app.db import models as m

STATE_PREFIX = "acct:"


def _creds(db: Session, account_id: str):
    account = db.get(m.BrokerAccountModel, account_id)
    if account is None:
        raise FyersAuthError(f"Broker account '{account_id}' not found")
    creds = decrypt_dict(account.encrypted_credentials) if account.encrypted_credentials else {}
    return account, creds.get("client_id", ""), creds.get("api_secret", ""), creds.get("redirect_uri", "")


def _all_creds(db: Session, account_id: str) -> dict:
    account = db.get(m.BrokerAccountModel, account_id)
    return decrypt_dict(account.encrypted_credentials) if account and account.encrypted_credentials else {}


def login_url(db: Session, account_id: str) -> str:
    _, client_id, secret, redirect = _creds(db, account_id)
    return fyers_auth.get_login_url(client_id, secret, redirect, state=f"{STATE_PREFIX}{account_id}")


def exchange(db: Session, account_id: str, auth_code: str) -> dict:
    account, client_id, secret, _ = _creds(db, account_id)
    response = fyers_auth.exchange_auth_code(auth_code, client_id, secret, account_id=account_id)
    account.connected = True
    account.connection_note = "FYERS connected."
    db.commit()
    return response


def status(db: Session, account_id: str) -> dict:
    account, client_id, secret, _ = _creds(db, account_id)
    st = fyers_auth.token_status(account_id)
    return {
        **st,
        "account_id": account_id,
        "broker": account.broker,
        "display_name": account.display_name,
        "credentials_configured": bool(client_id and secret),
        "connected": bool(account.connected and st.get("available")),
    }


def refresh(db: Session, account_id: str) -> dict:
    """Renew the account's access token without an interactive login.

    Tries the official refresh-token flow first (PIN required). FYERS currently
    rejects that API for SEBI compliance, so on failure it falls back to the
    fully-automatic TOTP login (login_id + pin + totp_secret on file).
    """
    account, client_id, secret, redirect = _creds(db, account_id)
    creds = _all_creds(db, account_id)
    try:
        response = fyers_auth.refresh_access_token(
            client_id, secret, creds.get("pin", ""), account_id=account_id
        )
        note = "FYERS connected (token auto-refreshed)."
    except FyersAuthError as refresh_error:
        try:
            response = fyers_auth.auto_login(
                client_id, secret, redirect,
                login_id=creds.get("login_id", ""),
                pin=creds.get("pin", ""),
                totp_secret=creds.get("totp_secret", ""),
                account_id=account_id,
            )
            note = "FYERS connected (automatic TOTP login)."
        except FyersAuthError as login_error:
            raise FyersAuthError(
                f"Automatic re-authentication failed. Refresh-token flow: {refresh_error} "
                f"| TOTP auto-login: {login_error}"
            ) from login_error
    account.connected = True
    account.connection_note = note
    db.commit()
    return response


def authorization(db: Session, account_id: str) -> str:
    """`client_id:access_token` for this account's FYERS REST/WS calls.

    If the stored access token is expired (they last ~1 trading day) and the
    account has its PIN on file, it is renewed automatically via the FYERS
    refresh-token flow — no interactive login.
    """
    _, client_id, _, _ = _creds(db, account_id)
    auth = fyers_auth.load_access_token(client_id, account_id=account_id)
    access_token = auth.split(":", 1)[1] if ":" in auth else auth
    if fyers_auth.access_token_expired(access_token):
        refresh(db, account_id)  # raises FyersAuthError when no PIN/refresh_token
        auth = fyers_auth.load_access_token(client_id, account_id=account_id)
    return auth


def market_authorization(db: Session, preferred_account_id: str | None = None) -> str | None:
    """An authorization usable for *market data* (history / live ticks).

    FYERS market data is account-agnostic — any one connected FYERS account's token
    can fetch history or stream ticks for any symbol. So for the (account-agnostic)
    paper-engine warm-up and live feed we prefer the strategy's own broker account,
    then fall back to *any* connected FYERS account. Returns None if none is
    connected (caller degrades gracefully). Order placement, by contrast, always
    uses the strategy's own account via `authorization()` — never this fallback.
    """
    from sqlalchemy import select

    candidates: list[str] = []
    if preferred_account_id:
        candidates.append(preferred_account_id)
    for acc in db.scalars(
        select(m.BrokerAccountModel).where(
            m.BrokerAccountModel.broker == "fyers",
            m.BrokerAccountModel.connected.is_(True),
        )
    ).all():
        if acc.id not in candidates:
            candidates.append(acc.id)
    for acc_id in candidates:
        try:
            return authorization(db, acc_id)
        except FyersAuthError:
            continue
    return None


def account_id_from_state(state: str | None) -> str | None:
    if state and state.startswith(STATE_PREFIX):
        return state[len(STATE_PREFIX):]
    return None
