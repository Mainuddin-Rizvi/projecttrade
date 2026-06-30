"""Execution & market-data endpoints: orders, paper status, live candles,
instrument chart, and the (offline-testable) 15m high-break simulator."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.brokers.registry import broker_registry
from app.core.db import get_db
from app.db import models as m
from app.domain.enums import ExecutionMode, StrategyStatus
from app.domain.schemas import Candle, CandleFeedRequest, OrderRequest
from app.db.repositories import RiskRepository, StrategyRepository, TradeRepository
from app.execution.engine import execution_engine
from app.execution.paper_live import live_paper_engine
from app.marketdata.fyers_live import fyers_live_feed
from app.strategies.high_break_15m import high_break_15m_simulator

router = APIRouter(tags=["market"])


def _strategy_or_404(db: Session, strategy_id: str):
    strategy = StrategyRepository(db).get(strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return strategy


def _account_or_404(db: Session, account_id: str) -> m.BrokerAccountModel:
    account = db.get(m.BrokerAccountModel, account_id)
    if not account:
        raise HTTPException(status_code=404, detail=f"Broker account '{account_id}' not found")
    return account


@router.post("/orders")
async def place_order(request: OrderRequest, db: Session = Depends(get_db)):
    risk = RiskRepository(db)
    limits = risk.get_limits()
    kill = risk.get_kill_switch()
    if request.mode == ExecutionMode.LIVE and not limits.master_live_enabled:
        raise HTTPException(status_code=403, detail="Live trading is disabled")
    try:
        return await execution_engine.place_order(request, limits, kill, db)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/orders/{order_id}/cancel")
async def cancel_order(order_id: str, account_id: str, db: Session = Depends(get_db)):
    account = _account_or_404(db, account_id)
    try:
        return await broker_registry.get(account.broker).cancel_order(order_id, account_id, db)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/accounts/{account_id}/live-positions")
async def live_positions(account_id: str, db: Session = Depends(get_db)):
    account = _account_or_404(db, account_id)
    try:
        return await broker_registry.get(account.broker).get_positions(account_id, db)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/accounts/{account_id}/live-orders")
async def live_orders(account_id: str, db: Session = Depends(get_db)):
    account = _account_or_404(db, account_id)
    try:
        return await broker_registry.get(account.broker).get_orders(account_id, db)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/paper/status")
def paper_status(db: Session = Depends(get_db)):
    running = [
        s.id for s in StrategyRepository(db).list()
        if s.mode == ExecutionMode.PAPER and s.status == StrategyStatus.RUNNING
        and s.symbol.strip() and live_paper_engine.supported(s)
    ]
    feed = live_paper_engine.status()
    return {
        "ready": bool(running) and all(sid in feed["prepared_strategies"] for sid in running),
        "running": running,
        "engine": feed,
        "note": "Live ticks require a FYERS token + SDK; candle/simulator path works offline.",
    }


@router.get("/paper/live-feed")
def paper_live_feed_status():
    return {"engine": live_paper_engine.status(), "fyers_feed": fyers_live_feed.status()}


@router.get("/live-candles")
def live_candles(symbol: str, limit: int = 500):
    runtimes = [r for r in live_paper_engine.runtime.values() if r.candles and r.candles[-1].symbol == symbol]
    candles = runtimes[0].candles[-limit:] if runtimes else []
    return {"symbol": symbol, "count": len(candles), "candles": candles}


@router.get("/instrument-chart")
def instrument_chart(symbol: str, timeframe: str = "5m", days: int = 5, db: Session = Depends(get_db)):
    """Historical candles for charting. Credential-gated (needs a connected FYERS account)."""
    from app.brokers import fyers_sessions
    from app.marketdata.fyers_history import FyersHistoryError, fetch_history

    auth = fyers_sessions.market_authorization(db)
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=max(1, days))
    try:
        candles = fetch_history(symbol, timeframe, start.isoformat(), end.isoformat(), authorization=auth)
    except FyersHistoryError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"symbol": symbol, "timeframe": timeframe, "count": len(candles), "candles": candles}


# ---- 15m high-break simulator (offline-testable; persists trades to DB) ----
@router.get("/strategies/{strategy_id}/simulator-status")
def simulator_status(strategy_id: str, db: Session = Depends(get_db)):
    strategy = _strategy_or_404(db, strategy_id)
    if strategy.strategy_type != high_break_15m_simulator.strategy_type:
        raise HTTPException(status_code=400, detail="Simulator status is for the 15m high-break strategy only")
    return high_break_15m_simulator.status(strategy)


@router.post("/strategies/{strategy_id}/feed-candle")
def feed_candle(strategy_id: str, request: CandleFeedRequest, db: Session = Depends(get_db)):
    strategy = _strategy_or_404(db, strategy_id)
    if strategy.status != StrategyStatus.RUNNING:
        raise HTTPException(status_code=400, detail="Strategy is not running")
    if request.strategy_id != strategy_id:
        raise HTTPException(status_code=400, detail="strategy_id mismatch")
    if strategy.strategy_type != high_break_15m_simulator.strategy_type:
        raise HTTPException(status_code=400, detail="This feed endpoint supports the 15m high-break strategy")
    candle = Candle(
        symbol=request.symbol, timeframe="15m", open=request.open, high=request.high,
        low=request.low, close=request.close, volume=request.volume, start=request.start, end=request.end,
    )
    trades = high_break_15m_simulator.on_candle(strategy, candle)
    repo = TradeRepository(db)
    for t in trades:
        repo.add(t)
    return {"accepted": True, "new_trades": trades, "status": high_break_15m_simulator.status(strategy)}


@router.post("/strategies/{strategy_id}/sample-15m-test")
def sample_15m_test(strategy_id: str, db: Session = Depends(get_db)):
    strategy = _strategy_or_404(db, strategy_id)
    if strategy.strategy_type != high_break_15m_simulator.strategy_type:
        raise HTTPException(status_code=400, detail="Sample test is for the 15m high-break strategy only")
    if not strategy.symbol.strip():
        raise HTTPException(status_code=400, detail="Assign a symbol to this deployment first")
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    base = now - timedelta(minutes=45)
    sample = [(100.0, 105.0, 98.0, 103.0), (103.0, 106.0, 101.0, 104.0),
              (104.0, 138.0, 103.0, 132.0), (132.0, 142.0, 126.0, 130.0)]
    repo = TradeRepository(db)
    new_trades = []
    for index, (o, h, l, c) in enumerate(sample):
        start = base + timedelta(minutes=15 * index)
        candle = Candle(symbol=strategy.symbol, timeframe="15m", open=o, high=h, low=l, close=c,
                        volume=0, start=start, end=start + timedelta(minutes=15))
        trades = high_break_15m_simulator.on_candle(strategy, candle)
        for t in trades:
            repo.add(t)
        new_trades.extend(trades)
    return {"accepted": True, "sample_candles": len(sample), "new_trades": new_trades,
            "status": high_break_15m_simulator.status(strategy)}
