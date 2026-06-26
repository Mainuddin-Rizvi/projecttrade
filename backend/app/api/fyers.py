"""FYERS authentication & feed control — per broker account (multi-account)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.brokers import fyers_auth, fyers_sessions
from app.brokers.fyers_auth import FyersAuthError
from app.core.db import get_db
from app.marketdata.fyers_live import fyers_live_feed

router = APIRouter(tags=["fyers"])


@router.get("/fyers/status")
def fyers_status(account_id: str | None = None, db: Session = Depends(get_db)):
    """Global token status (no account_id) or a specific account's FYERS status."""
    if account_id:
        try:
            return fyers_sessions.status(db, account_id)
        except FyersAuthError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
    return {**fyers_auth.token_status(), "feed": fyers_live_feed.status()}


@router.get("/fyers/accounts")
def fyers_accounts(db: Session = Depends(get_db)):
    """FYERS connection status for every FYERS broker account."""
    from app.db import models as m
    from sqlalchemy import select

    out = []
    for acc in db.scalars(select(m.BrokerAccountModel).where(m.BrokerAccountModel.broker == "fyers")).all():
        try:
            out.append(fyers_sessions.status(db, acc.id))
        except FyersAuthError:
            out.append({"account_id": acc.id, "display_name": acc.display_name, "available": False,
                        "connected": False, "credentials_configured": False})
    return out


@router.post("/fyers/reconnect-feed")
def reconnect_fyers_feed():
    if not fyers_auth.token_status().get("available"):
        raise HTTPException(status_code=401, detail="Fyers login required")
    fyers_live_feed.force_reconnect()
    return {"status": "connecting", "feed": fyers_live_feed.status()}


@router.get("/fyers/login")
def fyers_login(account_id: str | None = None, db: Session = Depends(get_db)):
    try:
        url = fyers_sessions.login_url(db, account_id) if account_id else fyers_auth.global_login_url()
        return RedirectResponse(url)
    except FyersAuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/fyers/callback", response_class=HTMLResponse)
def fyers_callback(
    auth_code: str | None = None,
    code: str | None = None,
    s: str | None = None,
    state: str | None = None,
    db: Session = Depends(get_db),
):
    token = auth_code or code
    if not token:
        raise HTTPException(status_code=400, detail="No auth_code/code received from Fyers")
    account_id = fyers_sessions.account_id_from_state(state)
    try:
        if account_id:
            response = fyers_sessions.exchange(db, account_id, token)
            who = account_id
        else:
            response = fyers_auth.global_exchange(token)
            who = "default account"
    except FyersAuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    status = response.get("s", "ok")
    fyers_live_feed.connect()
    return HTMLResponse(
        content=f"""
        <!doctype html><html lang="en"><head><meta charset="utf-8">
        <meta http-equiv="refresh" content="3;url=/"><title>Fyers Connected</title></head>
        <body style="font-family:Segoe UI,Arial;padding:32px;background:#0b1220;color:#e6edf6">
          <h2>Fyers authorization completed</h2>
          <p>Account: <b>{who}</b> &bull; Status: <b>{status}</b></p>
          <p>Access token saved for this account.</p>
          <p><a href="/" style="color:#5b9dff">Open SMA Trading &amp; Co dashboard</a></p>
        </body></html>
        """,
        status_code=200,
    )
