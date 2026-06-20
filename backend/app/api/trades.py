"""Trades, summary, metrics, and the composed dashboard payload."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.services.trade_service import TradeService

router = APIRouter(tags=["trades"])


@router.get("/trades")
def list_trades(db: Session = Depends(get_db)):
    return TradeService(db).list()


@router.get("/trades.csv")
def download_trades(db: Session = Depends(get_db)):
    body = TradeService(db).csv()
    return StreamingResponse(
        iter([body]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="sma-trade-log.csv"'},
    )


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    return TradeService(db).summary()


@router.get("/strategy-metrics")
def strategy_metrics(db: Session = Depends(get_db)):
    return TradeService(db).strategy_metrics()


@router.get("/dashboard/live")
def dashboard_live(db: Session = Depends(get_db)):
    return TradeService(db).dashboard_live()
