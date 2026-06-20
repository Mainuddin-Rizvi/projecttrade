"""Risk: kill switch and limits."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.domain.schemas import RiskLimits
from app.services.risk_service import RiskService

router = APIRouter(tags=["risk"])


@router.get("/risk")
def get_risk(db: Session = Depends(get_db)):
    return RiskService(db).state()


@router.post("/risk/kill-switch")
def set_kill_switch(enabled: bool, db: Session = Depends(get_db)):
    return RiskService(db).set_kill_switch(enabled)


@router.patch("/risk")
def update_risk(limits: RiskLimits, db: Session = Depends(get_db)):
    return RiskService(db).update_limits(limits)
