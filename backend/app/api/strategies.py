"""Strategy endpoints — paths preserved from the legacy contract."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.domain.schemas import (
    AdvancedStrategyConfig,
    StrategyCapitalUpdate,
    StrategyConfigUpdate,
    StrategyInstance,
    StrategyModeUpdate,
    StrategyNameUpdate,
    StrategySymbolUpdate,
)
from app.services.strategy_service import StrategyError, StrategyService

router = APIRouter(tags=["strategies"])


def _service(db: Session) -> StrategyService:
    return StrategyService(db)


def _guard(fn):
    try:
        return fn()
    except StrategyError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.get("/strategies")
def list_strategies(db: Session = Depends(get_db)):
    return _service(db).list()


@router.get("/strategy-template-metrics")
def strategy_template_metrics(db: Session = Depends(get_db)):
    return _service(db).template_metrics()


@router.post("/strategies")
def create_strategy(instance: StrategyInstance, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).create(instance))


@router.post("/strategies/{strategy_id}/start")
def start_strategy(strategy_id: str, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).start(strategy_id))


@router.post("/strategies/{strategy_id}/stop")
def stop_strategy(strategy_id: str, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).stop(strategy_id))


@router.patch("/strategies/{strategy_id}/name")
def rename_strategy(strategy_id: str, payload: StrategyNameUpdate, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).rename(strategy_id, payload))


@router.patch("/strategies/{strategy_id}/capital")
def update_strategy_capital(strategy_id: str, payload: StrategyCapitalUpdate, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).set_capital(strategy_id, payload))


@router.patch("/strategies/{strategy_id}/mode")
def update_strategy_mode(strategy_id: str, payload: StrategyModeUpdate, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).set_mode(strategy_id, payload))


@router.post("/strategies/{strategy_id}/clone")
def clone_strategy(strategy_id: str, payload: StrategySymbolUpdate, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).clone(strategy_id, payload))


@router.post("/strategies/{strategy_id}/apply-template/{template_id}")
def apply_strategy_template(strategy_id: str, template_id: str, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).apply_template(strategy_id, template_id))


@router.post("/strategies/{strategy_id}/unassign")
def unassign_strategy(strategy_id: str, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).unassign(strategy_id))


@router.delete("/strategies/{strategy_id}")
def delete_strategy(strategy_id: str, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).delete(strategy_id))


@router.post("/strategies/undo-delete/{undo_token}")
def undo_delete_strategy(undo_token: str, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).undo_delete(undo_token))


@router.patch("/strategies/{strategy_id}/symbol")
def update_strategy_symbol(strategy_id: str, payload: StrategySymbolUpdate, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).update_symbol(strategy_id, payload))


@router.patch("/strategies/{strategy_id}/config")
def update_strategy_config(strategy_id: str, payload: StrategyConfigUpdate, db: Session = Depends(get_db)):
    return _guard(lambda: _service(db).update_config(strategy_id, payload))


@router.patch("/strategies/{strategy_id}/advanced-config")
def update_strategy_advanced_config(strategy_id: str, payload: AdvancedStrategyConfig, db: Session = Depends(get_db)):
    """Full-coverage config (per-action timeframes, candle counts, all modes, rounding, charges)."""
    return _guard(lambda: _service(db).update_advanced_config(strategy_id, payload))
