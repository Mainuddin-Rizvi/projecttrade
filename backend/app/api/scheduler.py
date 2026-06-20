"""Market-session scheduler."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.domain.schemas import SchedulerUpdate
from app.services.scheduler_service import SchedulerError, SchedulerService

router = APIRouter(tags=["scheduler"])


@router.get("/scheduler")
def scheduler_status(db: Session = Depends(get_db)):
    return SchedulerService(db).status()


@router.patch("/scheduler")
def update_scheduler(payload: SchedulerUpdate, db: Session = Depends(get_db)):
    try:
        return SchedulerService(db).update(payload)
    except SchedulerError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
