"""FYERS authentication & feed control — per broker account (multi-account)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.brokers import fyers_sessions
from app.brokers.fyers_auth import FyersAuthError
from app.core.config import settings
from app.core.db import get_db
from app.marketdata.fyers_live import fyers_live_feed

router = APIRouter(tags=["fyers"])


@router.get("/fyers/status")
def fyers_status(account_id: str | None = None, db: Session = Depends(get_db)):
    """A specific account's FYERS status, or just the shared live-feed health."""
    if account_id:
        try:
            return fyers_sessions.status(db, account_id)
        except FyersAuthError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
    return {"feed": fyers_live_feed.status()}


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
    fyers_live_feed.force_reconnect()
    return {"status": "connecting", "feed": fyers_live_feed.status()}


@router.post("/fyers/refresh")
def fyers_refresh(account_id: str, db: Session = Depends(get_db)):
    """Renew the account's access token via the refresh-token flow (PIN on file),
    then reconnect the live feed with the fresh token."""
    try:
        response = fyers_sessions.refresh(db, account_id)
    except FyersAuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    fyers_live_feed.force_reconnect()
    return {"status": response.get("s", "ok"), "account_id": account_id,
            "feed": fyers_live_feed.status()}


@router.get("/fyers/login")
def fyers_login(account_id: str, db: Session = Depends(get_db)):
    try:
        return RedirectResponse(fyers_sessions.login_url(db, account_id))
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
    if not account_id:
        raise HTTPException(
            status_code=400,
            detail="Missing or unrecognized state parameter; cannot tell which broker account this login belongs to.",
        )
    try:
        response = fyers_sessions.exchange(db, account_id, token)
        who = account_id
    except FyersAuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    status = response.get("s", "ok")
    fyers_live_feed.connect()
    # The backend (this server, port 8000) is API-only and has no "/" page — the
    # dashboard lives on the frontend (settings.frontend_url, default :8080).
    dashboard_url = settings.frontend_url
    return HTMLResponse(
        content=f"""
        <!doctype html><html lang="en"><head><meta charset="utf-8">
        <meta http-equiv="refresh" content="3;url={dashboard_url}"><title>Fyers Connected</title></head>
        <body style="font-family:Segoe UI,Arial;padding:32px;background:#0b1220;color:#e6edf6">
          <h2>Fyers authorization completed</h2>
          <p>Account: <b>{who}</b> &bull; Status: <b>{status}</b></p>
          <p>Access token saved for this account.</p>
          <p><a href="{dashboard_url}" style="color:#5b9dff">Open SMA Trading &amp; Co dashboard</a></p>
        </body></html>
        """,
        status_code=200,
    )
