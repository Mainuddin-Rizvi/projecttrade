"""Audit & Reports endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.services.audit_service import AuditService

router = APIRouter(tags=["audit"])


@router.get("/audit/summary")
def audit_summary(level: str = "combined", db: Session = Depends(get_db)):
    """level: combined | strategy | symbol | trade"""
    return AuditService(db).summary(level)


@router.get("/audit/report.csv")
def audit_report_csv(db: Session = Depends(get_db)):
    body = AuditService(db).report_csv()
    return StreamingResponse(iter([body]), media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="sma-audit.csv"'})


@router.get("/audit/report.xlsx")
def audit_report_xlsx(db: Session = Depends(get_db)):
    data = AuditService(db).report_xlsx()
    return StreamingResponse(
        iter([data]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="sma-audit.xlsx"'},
    )
