"""FYERS authentication & feed control (credential-gated)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

from app.brokers.fyers_auth import FyersAuthError, exchange_auth_code, get_login_url, token_status
from app.marketdata.fyers_live import fyers_live_feed

router = APIRouter(tags=["fyers"])


@router.get("/fyers/status")
def fyers_status():
    return {**token_status(), "feed": fyers_live_feed.status()}


@router.post("/fyers/reconnect-feed")
def reconnect_fyers_feed():
    if not token_status().get("available"):
        raise HTTPException(status_code=401, detail="Fyers login required")
    fyers_live_feed.force_reconnect()
    return {"status": "connecting", "feed": fyers_live_feed.status()}


@router.get("/fyers/login")
def fyers_login():
    try:
        return RedirectResponse(get_login_url())
    except FyersAuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/fyers/callback", response_class=HTMLResponse)
def fyers_callback(auth_code: str | None = None, code: str | None = None, s: str | None = None):
    token = auth_code or code
    if not token:
        raise HTTPException(status_code=400, detail="No auth_code/code received from Fyers")
    try:
        response = exchange_auth_code(token)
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
          <p>Status: <b>{status}</b></p>
          <p>Access token saved. Live paper feed is reconnecting.</p>
          <p><a href="/" style="color:#5b9dff">Open SMA Trading &amp; Co dashboard</a></p>
        </body></html>
        """,
        status_code=200,
    )
