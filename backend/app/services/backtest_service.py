"""Backtest service.

Loads a strategy, applies symbol/capital/config overrides, runs the verbatim-ported
engine, and persists the full result to the `backtests` table. Real runs need FYERS
history (credential-gated); the engine itself is the same one the parity tests cover.
"""
from __future__ import annotations

import csv
import io

from sqlalchemy.orm import Session

from app.backtest.engine import BacktestEngine, backtest_engine
from app.brokers import fyers_sessions
from app.brokers.fyers_auth import FyersAuthError
from app.db import models as m
from app.db.repositories import StrategyRepository
from app.domain.schemas import BacktestRequest
from app.marketdata.fyers_history import FyersHistoryError, fetch_history

_ALLOWED_OVERRIDES = {
    "initial_sl_mode", "initial_sl_value", "trailing_sl_mode", "trailing_sl_every",
    "trailing_sl_by", "target_mode", "target_value", "profit_trail_mode",
    "profit_trail_every", "profit_lock_mode", "profit_lock_by", "apply_price_rounding",
}

_CSV_FIELDS = [
    "trade_no", "entry_time", "exit_time", "entry_price", "exit_price", "qty",
    "investment", "gross_pnl", "charges", "pnl", "capital_before", "capital_after",
    "return_pct", "exit_reason",
]


class BacktestError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class BacktestService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def run(self, request: BacktestRequest) -> dict:
        strategy = StrategyRepository(self.db).get(request.strategy_id)
        if not strategy:
            raise BacktestError("Strategy not found", status_code=404)
        instance = strategy.model_copy(deep=True)
        if request.symbol:
            instance.symbol = request.symbol
        if request.capital is not None:
            instance.capital = request.capital
        for key, value in request.config_overrides.items():
            if key in _ALLOWED_OVERRIDES:
                instance.config[key] = value
        # Use the strategy's broker-account FYERS token when available (multi-account),
        # otherwise fall back to the global credentials.
        engine = backtest_engine
        if instance.broker_account_id:
            try:
                auth = fyers_sessions.authorization(self.db, instance.broker_account_id)
                engine = BacktestEngine(
                    history_provider=lambda s, tf, f, t: fetch_history(s, tf, f, t, authorization=auth)
                )
            except FyersAuthError:
                engine = backtest_engine  # account not connected yet → global/default
        try:
            result = engine.run(instance, request.date_from, request.date_to)
        except (ValueError, FyersHistoryError) as exc:
            raise BacktestError(str(exc))
        # persist
        self.db.add(m.BacktestModel(id=result["backtest_id"], strategy_id=instance.id, result=result))
        self.db.commit()
        return result

    def get(self, backtest_id: str) -> dict:
        row = self.db.get(m.BacktestModel, backtest_id)
        if not row:
            raise BacktestError("Backtest result not found", status_code=404)
        return row.result

    def trades_csv(self, backtest_id: str) -> str:
        result = self.get(backtest_id)
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=_CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(result.get("trades", []))
        return out.getvalue()
