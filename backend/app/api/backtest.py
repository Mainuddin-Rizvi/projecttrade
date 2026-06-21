"""Backtest endpoints (paths preserved)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.domain.schemas import BacktestRequest
from app.services.backtest_service import BacktestError, BacktestService

router = APIRouter(tags=["backtest"])


@router.post("/backtests")
def run_backtest(request: BacktestRequest, db: Session = Depends(get_db)):
    try:
        return BacktestService(db).run(request)
    except BacktestError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.get("/backtests/{backtest_id}")
def get_backtest(backtest_id: str, db: Session = Depends(get_db)):
    try:
        return BacktestService(db).get(backtest_id)
    except BacktestError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.get("/backtests/{backtest_id}/trades.csv")
def download_backtest_trades(backtest_id: str, db: Session = Depends(get_db)):
    try:
        body = BacktestService(db).trades_csv(backtest_id)
    except BacktestError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
    return StreamingResponse(
        iter([body]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="backtest-{backtest_id}.csv"'},
    )
