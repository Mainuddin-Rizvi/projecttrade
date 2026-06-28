"""Users, brokers, and account creation."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.domain.schemas import AccountAssignStrategy, AccountCreate, AccountCredentialsUpdate, AccountProfileUpdate
from app.services.account_service import AccountError, AccountService

router = APIRouter(tags=["accounts"])


@router.get("/users")
def list_users(db: Session = Depends(get_db)):
    return AccountService(db).list_users()


@router.get("/brokers")
def list_brokers(db: Session = Depends(get_db)):
    return AccountService(db).list_brokers()


@router.get("/account-metrics")
def account_metrics(db: Session = Depends(get_db)):
    return AccountService(db).account_metrics()


@router.post("/accounts")
def create_account(payload: AccountCreate, db: Session = Depends(get_db)):
    try:
        return AccountService(db).create_account(payload)
    except AccountError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.patch("/accounts/{account_id}/credentials")
def update_account_credentials(account_id: str, payload: AccountCredentialsUpdate, db: Session = Depends(get_db)):
    try:
        return AccountService(db).update_credentials(account_id, payload)
    except AccountError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.patch("/accounts/{account_id}/profile")
def update_account_profile(account_id: str, payload: AccountProfileUpdate, db: Session = Depends(get_db)):
    try:
        return AccountService(db).update_profile(account_id, payload)
    except AccountError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.post("/accounts/{account_id}/strategies")
def assign_strategy(account_id: str, payload: AccountAssignStrategy, db: Session = Depends(get_db)):
    try:
        return AccountService(db).assign_strategy(account_id, payload.strategy_id)
    except AccountError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.delete("/accounts/{account_id}")
def delete_account(account_id: str, db: Session = Depends(get_db)):
    try:
        return AccountService(db).delete_account(account_id)
    except AccountError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.get("/indstocks/status")
def indstocks_status():
    token = bool(settings.indstocks_api_token)
    rest = bool(settings.indstocks_api_base_url)
    ws = bool(settings.indstocks_websocket_url)
    static_ip = bool(settings.indstocks_static_ip)
    ready = token and rest and ws
    return {
        "configured": ready,
        "connected": False,
        "paper_market_data_ready": ready,
        "live_order_ready": ready and static_ip,
        "token_configured": token,
        "rest_url_configured": rest,
        "websocket_url_configured": ws,
        "static_ip_configured": static_ip,
        "required_next_step": (
            "Add the authorized API token, REST URL, WebSocket URL and whitelisted static IP."
            if not ready or not static_ip
            else "Adapter authentication and field mapping can now be validated."
        ),
    }
