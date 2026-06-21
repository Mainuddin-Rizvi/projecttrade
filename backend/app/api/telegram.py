"""Telegram Trade Bridge endpoints (paths preserved from the legacy contract)."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.domain.schemas import TelegramConfigUpdate
from app.services.telegram_service import TelegramService

router = APIRouter(tags=["telegram"])


def _svc(db: Session) -> TelegramService:
    return TelegramService(db)


@router.get("/telegram/status")
def telegram_status(db: Session = Depends(get_db)):
    return _svc(db).status()


@router.get("/telegram/history")
def telegram_history(limit: int = 1000, db: Session = Depends(get_db)):
    return _svc(db).history(limit)


@router.put("/telegram/config")
def update_telegram_config(payload: TelegramConfigUpdate, db: Session = Depends(get_db)):
    return _svc(db).update_config(payload)


@router.post("/telegram/test-command")
def test_telegram_command(payload: dict = Body(...), db: Session = Depends(get_db)):
    text = (payload or {}).get("text", "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="text is required")
    return _svc(db).test_command(text)


@router.post("/telegram/send-command")
def send_telegram_command(payload: dict = Body(...), db: Session = Depends(get_db)):
    text = (payload or {}).get("text", "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="text is required")
    return _svc(db).send_command(text)


@router.post("/telegram/quick-exit")
def telegram_quick_exit(db: Session = Depends(get_db)):
    return _svc(db).quick_exit()


@router.delete("/telegram/logs")
def clear_telegram_logs(db: Session = Depends(get_db)):
    return _svc(db).clear_logs()


@router.delete("/telegram/logs/{log_id}")
def delete_telegram_log(log_id: str, db: Session = Depends(get_db)):
    if not _svc(db).delete_log(log_id):
        raise HTTPException(status_code=404, detail="Log not found")
    return {"deleted": log_id}


@router.get("/telegram/logs.csv")
def download_telegram_logs(db: Session = Depends(get_db)):
    body = _svc(db).logs_csv()
    return StreamingResponse(iter([body]), media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="telegram-commands.csv"'})


@router.get("/telegram/trades.csv")
def download_telegram_trades(db: Session = Depends(get_db)):
    body = _svc(db).trades_csv()
    return StreamingResponse(iter([body]), media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="telegram-trades.csv"'})


@router.get("/telegram/archive/status")
def telegram_archive_status(db: Session = Depends(get_db)):
    return _svc(db).archive_status()
