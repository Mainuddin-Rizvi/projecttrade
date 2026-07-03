"""Strategy lifecycle + metrics service.

Ports the legacy strategy handlers (create/start/stop/rename/capital/mode/clone/
apply-template/unassign/delete+undo/symbol/config) onto the DB repositories. The
template-vs-deployment model is preserved. Audit-file P&L corrections (which the
legacy code layered on top from reports/*.json) are a Phase 4 concern; Phase 1
metrics are computed directly from stored trades.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone, tzinfo
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m
from app.db.repositories import StrategyRepository, strategy_to_domain
from app.domain.enums import ExecutionMode, StrategyStatus
from app.domain.schemas import (
    AdvancedStrategyConfig,
    StrategyBuilderRequest,
    StrategyCapitalUpdate,
    StrategyConfigUpdate,
    StrategyInstance,
    StrategyModeUpdate,
    StrategyNameUpdate,
    StrategySymbolUpdate,
    timeframe_from_unit,
)

IST: tzinfo = ZoneInfo("Asia/Kolkata")


class StrategyError(Exception):
    """Raised for invalid lifecycle transitions; mapped to HTTP 409/422 by the router."""

    def __init__(self, message: str, status_code: int = 409) -> None:
        super().__init__(message)
        self.status_code = status_code


def _reset_paper_engine(strategy_id: str) -> None:
    """Discard live paper-engine runtime when a strategy's instrument/rules change."""
    from app.execution.paper_live import live_paper_engine

    live_paper_engine.reset_strategy(strategy_id)


class StrategyService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = StrategyRepository(db)

    # ---- queries ----
    def list(self) -> list[StrategyInstance]:
        return self.repo.list()

    def get_or_404(self, strategy_id: str) -> StrategyInstance:
        strategy = self.repo.get(strategy_id)
        if not strategy:
            raise StrategyError("Strategy not found", status_code=404)
        return strategy

    # ---- lifecycle ----
    def create(self, instance: StrategyInstance) -> StrategyInstance:
        if self.repo.get(instance.id):
            raise StrategyError("Strategy id already exists", status_code=409)
        return self.repo.upsert(instance)

    def start(self, strategy_id: str) -> StrategyInstance:
        strategy = self.get_or_404(strategy_id)
        if strategy.is_template:
            raise StrategyError(
                "Reusable templates cannot run directly. Assign the template to an instrument first."
            )
        if not strategy.symbol or not strategy.symbol.strip():
            raise StrategyError("Assign a valid broker symbol before starting the strategy")
        for other in self.repo.list():
            if (
                other.id != strategy.id
                and not other.is_template
                and other.status == StrategyStatus.RUNNING
                and other.template_id == strategy.template_id
                and other.symbol == strategy.symbol
                and other.user_id == strategy.user_id
                and other.broker_account_id == strategy.broker_account_id
            ):
                raise StrategyError(
                    f"Duplicate deployment is already running: {other.name} ({other.symbol})"
                )
        strategy.status = StrategyStatus.RUNNING
        saved = self.repo.upsert(strategy)
        # Register with the live paper engine (paper mode + supported types only).
        if saved.mode == ExecutionMode.PAPER:
            from app.execution.paper_live import live_paper_engine

            live_paper_engine.register(saved)
            if saved.symbol:
                from app.marketdata.fyers_live import fyers_live_feed

                fyers_live_feed.ensure_subscribed({saved.symbol})
        return saved

    def stop(self, strategy_id: str) -> StrategyInstance:
        strategy = self.get_or_404(strategy_id)
        strategy.status = StrategyStatus.STOPPED
        from app.execution.paper_live import live_paper_engine

        live_paper_engine.unregister(strategy_id)
        return self.repo.upsert(strategy)

    def rename(self, strategy_id: str, payload: StrategyNameUpdate) -> StrategyInstance:
        strategy = self.get_or_404(strategy_id)
        strategy.name = payload.name.strip()
        return self.repo.upsert(strategy)

    def set_capital(self, strategy_id: str, payload: StrategyCapitalUpdate) -> StrategyInstance:
        strategy = self.get_or_404(strategy_id)
        strategy.capital = payload.capital
        return self.repo.upsert(strategy)

    def set_mode(self, strategy_id: str, payload: StrategyModeUpdate) -> StrategyInstance:
        strategy = self.get_or_404(strategy_id)
        if strategy.status == StrategyStatus.RUNNING:
            raise StrategyError("Stop the strategy before changing Paper/Live mode")
        strategy.mode = ExecutionMode(payload.mode)
        return self.repo.upsert(strategy)

    def clone(self, strategy_id: str, payload: StrategySymbolUpdate) -> StrategyInstance:
        source = self.get_or_404(strategy_id)
        symbol = payload.symbol.strip()
        if not symbol:
            raise StrategyError("A valid broker symbol is required", status_code=422)
        template_id = source.template_id or (source.id if source.is_template else None)
        user_id = payload.user_id or source.user_id
        broker_account_id = payload.broker_account_id or source.broker_account_id
        for other in self.repo.list():
            if (
                not other.is_template
                and other.template_id == template_id
                and other.symbol == symbol
                and other.user_id == user_id
                and other.broker_account_id == broker_account_id
            ):
                raise StrategyError(f"This strategy is already assigned to {symbol}")
        clone = source.model_copy(deep=True)
        clone.id = f"{source.id}-{uuid4().hex[:8]}"
        clone.symbol = symbol
        clone.is_template = False
        clone.template_id = template_id
        clone.created_at = datetime.now(timezone.utc)
        clone.user_id = user_id
        clone.broker_account_id = broker_account_id
        clone.timeframe = payload.timeframe or source.timeframe
        clone.config.update(
            {
                "instrument_name": payload.instrument_name,
                "instrument_expiry": payload.expiry,
                "instrument_strike": payload.strike,
                "instrument_option_type": payload.option_type,
            }
        )
        clone.status = StrategyStatus.STOPPED
        return self.repo.upsert(clone)

    def apply_template(self, strategy_id: str, template_id: str) -> StrategyInstance:
        strategy = self.get_or_404(strategy_id)
        template = self.get_or_404(template_id)
        if strategy.status == StrategyStatus.RUNNING:
            raise StrategyError("Stop the strategy before changing its rules")
        strategy.strategy_type = template.strategy_type
        strategy.template_id = template.template_id or template.id
        strategy.is_template = False
        strategy.timeframe = template.timeframe
        strategy.capital = template.capital
        instrument = {
            key: strategy.config.get(key)
            for key in ("instrument_name", "instrument_expiry", "instrument_strike", "instrument_option_type")
        }
        strategy.config = {**template.config, **instrument}
        strategy.name = template.name
        _reset_paper_engine(strategy_id)
        return self.repo.upsert(strategy)

    def unassign(self, strategy_id: str) -> dict:
        strategy = self.get_or_404(strategy_id)
        if strategy.is_template:
            raise StrategyError("A reusable strategy template cannot be unassigned")
        _reset_paper_engine(strategy_id)
        self.repo.delete(strategy_id)
        return {"deleted_deployment": strategy_id}

    def delete(self, strategy_id: str) -> dict:
        strategy = self.get_or_404(strategy_id)
        if strategy.status == StrategyStatus.RUNNING:
            raise StrategyError("Stop the strategy before deleting it")
        related = [strategy]
        if strategy.is_template:
            related.extend(
                item for item in self.repo.list()
                if item.id != strategy.id and item.template_id == strategy.id
            )
        running = [item.name for item in related if item.status == StrategyStatus.RUNNING]
        if running:
            raise StrategyError("Stop all strategy deployments before deleting this template")
        token = self._remember_deleted(related)
        for item in related:
            _reset_paper_engine(item.id)
            self.repo.delete(item.id)
        return {"deleted": strategy.id, "deleted_count": len(related), "undo_token": token}

    def undo_delete(self, token: str) -> dict:
        snap = self.db.get(m.DeletedStrategySnapshotModel, token)
        if not snap:
            raise StrategyError("Deleted strategy snapshot is no longer available", status_code=404)
        restored: list[str] = []
        for item in snap.strategies:
            strategy = StrategyInstance.model_validate(item)
            if self.repo.get(strategy.id):
                continue
            self.repo.upsert(strategy)
            restored.append(strategy.id)
        self.db.delete(snap)
        self.db.commit()
        if not restored:
            raise StrategyError("Deleted strategy snapshot is no longer available", status_code=404)
        return {"restored": restored, "restored_count": len(restored)}

    def update_symbol(self, strategy_id: str, payload: StrategySymbolUpdate) -> StrategyInstance:
        strategy = self.get_or_404(strategy_id)
        symbol = payload.symbol.strip()
        if not symbol:
            raise StrategyError("A valid broker symbol is required", status_code=422)
        next_timeframe = payload.timeframe or strategy.timeframe
        if strategy.strategy_type == "previous_15m_high_break":
            next_timeframe = "15m"
        if strategy.symbol != symbol or strategy.timeframe != next_timeframe:
            _reset_paper_engine(strategy_id)
        strategy.symbol = symbol
        strategy.timeframe = next_timeframe
        strategy.config.update(
            {
                "instrument_name": payload.instrument_name,
                "instrument_expiry": payload.expiry,
                "instrument_strike": payload.strike,
                "instrument_option_type": payload.option_type,
            }
        )
        return self.repo.upsert(strategy)

    def update_config(self, strategy_id: str, payload: StrategyConfigUpdate) -> StrategyInstance:
        strategy = self.get_or_404(strategy_id)
        if strategy.status == StrategyStatus.RUNNING:
            raise StrategyError("Stop the strategy before changing its configuration")
        values = payload.model_dump()
        strategy.timeframe = values.pop("timeframe")
        strategy.capital = values.pop("capital")
        strategy.config.update(values)
        # Keep legacy simulator keys in sync.
        if payload.initial_sl_mode == "PERCENT":
            strategy.config["initial_sl_pct"] = payload.initial_sl_value
        if payload.target_mode == "PERCENT":
            strategy.config["target_pct"] = payload.target_value
        if payload.trailing_sl_mode == "POINTS":
            strategy.config["sl_trail_every_points"] = payload.trailing_sl_every
            strategy.config["sl_trail_by_points"] = payload.trailing_sl_by
        if payload.profit_trail_mode == "PERCENT":
            strategy.config["profit_lock_every_pct_above_target"] = payload.profit_trail_every
        if payload.profit_lock_mode == "POINTS":
            strategy.config["profit_lock_by_points"] = payload.profit_lock_by
        return self.repo.upsert(strategy)

    def update_advanced_config(self, strategy_id: str, payload: AdvancedStrategyConfig) -> StrategyInstance:
        """Full-coverage config merge — the entire rule set is stored in JSONB (DB level).

        Accepts both the structured rule boxes (new redesigned editor) and the flat
        engine keys; derives the flat keys from the boxes so the built-in engines keep
        working unchanged.
        """
        strategy = self.get_or_404(strategy_id)
        if strategy.status == StrategyStatus.RUNNING:
            raise StrategyError("Stop the strategy before changing its configuration")
        values = payload.model_dump(exclude_none=True)
        # Execution timeframe (value+unit preferred, else legacy string).
        tf_value = values.pop("timeframe_value", None)
        tf_unit = values.pop("timeframe_unit", None)
        tf = values.pop("timeframe", None)
        if tf_value is not None and tf_unit is not None:
            strategy.timeframe = timeframe_from_unit(tf_value, tf_unit)
            strategy.config["timeframe_value"] = tf_value
            strategy.config["timeframe_unit"] = tf_unit
        elif tf:
            strategy.timeframe = tf
        if "capital" in values:
            strategy.capital = values.pop("capital")
        mode = values.pop("mode", None)
        if mode:
            strategy.mode = ExecutionMode(mode)
        strategy.config.update(values)
        self._sync_engine_keys(strategy.config)
        _reset_paper_engine(strategy_id)
        return self.repo.upsert(strategy)

    @staticmethod
    def _sync_engine_keys(cfg: dict) -> None:
        """Derive the flat keys the execution/backtest engines read from the structured
        rule boxes, then keep the legacy simulator aliases in sync. Idempotent."""
        sl = cfg.get("stop_loss")
        if isinstance(sl, dict):
            cfg["initial_sl_mode"] = sl.get("mode", cfg.get("initial_sl_mode", "PERCENT"))
            cfg["initial_sl_value"] = sl.get("value", cfg.get("initial_sl_value", 1))
            cfg["initial_sl_buffer"] = sl.get("buffer", cfg.get("initial_sl_buffer", 0))
            cfg["initial_sl_buffer_unit"] = sl.get("buffer_unit", cfg.get("initial_sl_buffer_unit", "POINTS"))
            cfg["sl_order_type"] = sl.get("order_type", cfg.get("sl_order_type", "LIMIT"))
        ts = cfg.get("trailing_stop")
        if isinstance(ts, dict):
            cfg["trailing_sl_enabled"] = ts.get("enabled", cfg.get("trailing_sl_enabled", True))
            cfg["trailing_sl_mode"] = ts.get("mode", cfg.get("trailing_sl_mode", "POINTS"))
            cfg["trailing_sl_every"] = ts.get("value", ts.get("every", cfg.get("trailing_sl_every", 1)))
            cfg["trailing_sl_by"] = ts.get("by", ts.get("value", cfg.get("trailing_sl_by", 1)))
            cfg["trailing_sl_buffer"] = ts.get("buffer", cfg.get("trailing_sl_buffer", 0))
            cfg["trailing_sl_buffer_unit"] = ts.get("buffer_unit", cfg.get("trailing_sl_buffer_unit", "POINTS"))
            cfg["tsl_order_type"] = ts.get("order_type", cfg.get("tsl_order_type", "LIMIT"))
        targets = cfg.get("targets")
        if isinstance(targets, list) and targets and isinstance(targets[0], dict):
            cfg["target_mode"] = targets[0].get("mode", cfg.get("target_mode", "PERCENT"))
            cfg["target_value"] = targets[0].get("value", cfg.get("target_value", 15))
            cfg["target_buffer"] = targets[0].get("buffer", cfg.get("target_buffer", 0))
            cfg["target_buffer_unit"] = targets[0].get("buffer_unit", cfg.get("target_buffer_unit", "POINTS"))
            cfg["target_order_type"] = targets[0].get("order_type", cfg.get("target_order_type", "LIMIT"))
            cfg["target_qty_pcts"] = [t.get("qty_pct", 100) for t in targets if isinstance(t, dict)]
        # Merged Profit Trailing / Lock box (one section — starts after the 1st
        # target). Falls back to the old separate profit_lock + trailing_target.
        pt = cfg.get("profit_trailing")
        if isinstance(pt, dict):
            cfg["target_trailing_enabled"] = pt.get("enabled", False)
            cfg["profit_trail_mode"] = pt.get("mode", cfg.get("profit_trail_mode", "PERCENT"))
            cfg["profit_trail_every"] = pt.get("value", cfg.get("profit_trail_every", 5))
            cfg["profit_lock_mode"] = pt.get("mode", cfg.get("profit_lock_mode", "POINTS"))
            cfg["profit_lock_by"] = pt.get("by", cfg.get("profit_lock_by", 1))
            cfg["profit_trail_buffer"] = pt.get("buffer", cfg.get("profit_trail_buffer", 0))
            cfg["profit_trail_buffer_unit"] = pt.get("buffer_unit", cfg.get("profit_trail_buffer_unit", "POINTS"))
            cfg["profit_order_type"] = pt.get("order_type", cfg.get("profit_order_type", "LIMIT"))
        else:
            pl = cfg.get("profit_lock")
            if isinstance(pl, dict):
                cfg["profit_lock_mode"] = pl.get("mode", cfg.get("profit_lock_mode", "POINTS"))
                cfg["profit_lock_by"] = pl.get("value", cfg.get("profit_lock_by", 1))
                cfg["profit_trail_mode"] = pl.get("trail_mode", cfg.get("profit_trail_mode", "PERCENT"))
                cfg["profit_trail_every"] = pl.get("trail_every", cfg.get("profit_trail_every", 5))
            tt = cfg.get("trailing_target")
            if isinstance(tt, dict):
                cfg["target_trailing_enabled"] = tt.get("enabled", False)

        # Legacy simulator aliases (used by the audited built-in engines).
        if cfg.get("initial_sl_mode") == "PERCENT" and "initial_sl_value" in cfg:
            cfg["initial_sl_pct"] = cfg["initial_sl_value"]
        if cfg.get("target_mode") == "PERCENT" and "target_value" in cfg:
            cfg["target_pct"] = cfg["target_value"]
        if cfg.get("trailing_sl_mode") == "POINTS":
            if "trailing_sl_every" in cfg:
                cfg["sl_trail_every_points"] = cfg["trailing_sl_every"]
            if "trailing_sl_by" in cfg:
                cfg["sl_trail_by_points"] = cfg["trailing_sl_by"]
        if cfg.get("profit_trail_mode") == "PERCENT" and "profit_trail_every" in cfg:
            cfg["profit_lock_every_pct_above_target"] = cfg["profit_trail_every"]
        if cfg.get("profit_lock_mode") == "POINTS" and "profit_lock_by" in cfg:
            cfg["profit_lock_by_points"] = cfg["profit_lock_by"]

    def build(self, payload: StrategyBuilderRequest) -> dict:
        """Create a multi-condition strategy from the visual builder."""
        slug = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-") or "strategy"
        strategy_id = f"{slug}-{uuid4().hex[:8]}"
        if payload.broker_account_id:
            account = self.db.get(m.BrokerAccountModel, payload.broker_account_id)
            if not account:
                raise StrategyError("Selected broker account not found", status_code=404)
            user_id, account_id = account.user_id, account.id
        else:
            user_id, account_id = self._default_owner()
        timeframe = payload.execution_timeframe or timeframe_from_unit(
            payload.execution_timeframe_value, payload.execution_timeframe_unit
        )
        config = {
            "condition_logic": payload.condition_logic,
            "conditions": [c.model_dump(mode="json") for c in payload.conditions],
            "entry_order_type": payload.entry_order_type,
            "fractal_bars": payload.fractal_bars,
            "stop_loss": payload.stop_loss.model_dump(mode="json"),
            "trailing_stop": payload.trailing_stop.model_dump(mode="json"),
            "targets": [t.model_dump(mode="json") for t in payload.targets],
            "trailing_target": payload.trailing_target.model_dump(mode="json"),
            "profit_lock": payload.profit_lock.model_dump(mode="json"),
            "apply_price_rounding": payload.apply_price_rounding,
            "auto_start_paper": payload.auto_start_paper,
            "execution_timeframe_value": payload.execution_timeframe_value,
            "execution_timeframe_unit": payload.execution_timeframe_unit,
        }
        if payload.profit_trailing is not None:
            config["profit_trailing"] = payload.profit_trailing.model_dump(mode="json")
        self._sync_engine_keys(config)
        instance = StrategyInstance(
            id=strategy_id,
            user_id=user_id,
            name=payload.name,
            strategy_type="multi_condition_builder",
            broker_account_id=account_id,
            symbol=payload.symbol,
            timeframe=timeframe,
            mode=ExecutionMode(payload.mode),
            status=StrategyStatus.RUNNING if payload.auto_start_paper else StrategyStatus.STOPPED,
            capital=payload.capital,
            config=config,
        )
        saved = self.repo.upsert(instance)
        return {
            "strategy": saved,
            "deployment": {
                "mode": "PAPER",
                "status": saved.status.value,
                "message": (
                    "Multi-condition strategy created. Note: the indicator compiler for "
                    "live execution / backtest of builder strategies is not attached yet."
                ),
            },
        }

    def _default_owner(self) -> tuple[str, str]:
        users = self.db.scalars(select(m.UserModel)).all()
        user_id = users[0].id if users else "operator"
        accounts = self.db.scalars(select(m.BrokerAccountModel)).all()
        paper = next((a for a in accounts if a.broker == "paper"), accounts[0] if accounts else None)
        return user_id, (paper.id if paper else "paper-fyers")

    # ---- metrics (trade-based; audit corrections arrive in Phase 4) ----
    def template_metrics(self) -> list[dict]:
        today = datetime.now(IST).date()
        cutoff = today - timedelta(days=1)
        trades = self.db.scalars(select(m.TradeModel)).all()
        strategies = {s.id: s for s in self.repo.list()}
        results = []
        for template in (s for s in strategies.values() if s.is_template):
            capital = float(template.capital)
            cumulative_pnl = today_pnl = 0.0
            cumulative_trades = today_trades = 0
            for trade in self._dedup_template_trades(trades, template, strategies):
                exit_date = trade.exit_time.astimezone(IST).date()
                pnl = self._scaled_pnl(trade, capital)
                if pnl is None:
                    continue
                if exit_date <= cutoff:
                    cumulative_pnl += pnl
                    cumulative_trades += 1
                elif exit_date == today:
                    today_pnl += pnl
                    today_trades += 1
            results.append(
                {
                    "strategy_id": template.id,
                    "capital": capital,
                    "cumulative_pnl": round(cumulative_pnl, 2),
                    "cumulative_pnl_percent": round((cumulative_pnl / capital) * 100, 2) if capital else 0,
                    "cumulative_trades": cumulative_trades,
                    "today_pnl": round(today_pnl, 2),
                    "today_pnl_percent": round((today_pnl / capital) * 100, 2) if capital else 0,
                    "today_trades": today_trades,
                    "live_pnl": 0.0,
                    "live_pnl_percent": 0.0,
                    "up_to_date": cutoff.isoformat(),
                    "pnl": round(cumulative_pnl, 2),
                    "trades": cumulative_trades,
                }
            )
        return results

    @staticmethod
    def _scaled_pnl(trade: m.TradeModel, capital: float) -> float | None:
        simulated_qty = math.floor(capital / trade.entry_price) if trade.entry_price > 0 else 0
        if simulated_qty < 1:
            return None
        gross = (trade.exit_price - trade.entry_price) * simulated_qty
        scaled_charges = float(trade.charges or 0) * simulated_qty / trade.qty if trade.qty > 0 else 0.0
        return gross - scaled_charges

    @staticmethod
    def _dedup_template_trades(trades, template, strategies):
        unique = {}
        for trade in trades:
            source = strategies.get(trade.strategy_id)
            if not (source and not source.is_template and source.template_id == template.id):
                continue
            key = (
                trade.symbol,
                trade.entry_time,
                trade.exit_time,
                round(trade.entry_price, 4),
                round(trade.exit_price, 4),
                trade.qty,
            )
            unique.setdefault(key, trade)
        return list(unique.values())

    def _remember_deleted(self, strategies: list[StrategyInstance]) -> str:
        token = uuid4().hex
        self.db.add(
            m.DeletedStrategySnapshotModel(
                token=token,
                strategies=[s.model_dump(mode="json") for s in strategies],
            )
        )
        self.db.commit()
        return token
