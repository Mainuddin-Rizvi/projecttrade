"""Trades, summary, per-deployment metrics, and the composed dashboard payload."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m
from app.db.repositories import RiskRepository, TradeRepository, trade_to_domain

IST = ZoneInfo("Asia/Kolkata")


class TradeService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = TradeRepository(db)

    def list(self):
        return self.repo.list()

    def csv(self) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "entry_time", "exit_time", "strategy_id", "symbol", "qty",
            "entry_price", "exit_price", "gross_pnl", "charges", "net_pnl",
            "exit_reason", "mode",
        ])
        for t in self.repo.list():
            writer.writerow([
                t.entry_time.isoformat(), t.exit_time.isoformat(), t.strategy_id, t.symbol,
                t.qty, t.entry_price, t.exit_price, t.gross_pnl, t.charges, t.pnl,
                t.exit_reason, t.mode,
            ])
        return output.getvalue()

    def summary(self) -> dict:
        count = lambda model: self.db.scalar(select(func.count()).select_from(model)) or 0
        risk = RiskRepository(self.db)
        limits = risk.get_limits()
        return {
            "users": count(m.UserModel),
            "brokers": count(m.BrokerAccountModel),
            "strategies": count(m.StrategyModel),
            "open_positions": count(m.PositionModel),
            "trades": count(m.TradeModel),
            "kill_switch": risk.get_kill_switch(),
            "live_enabled": limits.master_live_enabled,
            "paper_feed_attached": False,  # wired in Phase 2
        }

    def strategy_metrics(self) -> list[dict]:
        today = datetime.now(IST).date()
        trades = [trade_to_domain(t) for t in self.db.scalars(select(m.TradeModel)).all()]
        rows = []
        for strategy in self.db.scalars(select(m.StrategyModel)).all():
            if strategy.is_template:
                continue
            s_trades = [t for t in trades if t.strategy_id == strategy.id]
            today_trades = [t for t in s_trades if t.exit_time.astimezone(IST).date() == today]
            cumulative_pnl = round(sum(t.pnl for t in s_trades), 2)
            rows.append(
                {
                    "strategy_id": strategy.id,
                    "strategy_name": strategy.name,
                    "symbol": strategy.symbol,
                    "status": strategy.status,
                    "today_trades": len(today_trades),
                    "today_pnl": round(sum(t.pnl for t in today_trades), 2),
                    "cumulative_trades": len(s_trades),
                    "cumulative_pnl": cumulative_pnl,
                    "open_positions": 0,
                    "current_trade_pnl": None,
                    "audited_dates": [],
                }
            )
        return rows

    def dashboard_live(self) -> dict:
        from app.services.account_service import AccountService

        return {
            "summary": self.summary(),
            "paper_status": {"ready": False, "running": [], "note": "Live paper feed lands in Phase 2."},
            "account_metrics": AccountService(self.db).account_metrics(),
            "strategy_metrics": self.strategy_metrics(),
            "recent_trades": self.repo.list()[-30:],
            "server_time": datetime.now(timezone.utc),
        }
