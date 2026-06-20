"""Risk configuration service: kill switch, limits, master-live."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.repositories import RiskRepository
from app.domain.schemas import RiskLimits


class RiskService:
    def __init__(self, db: Session) -> None:
        self.repo = RiskRepository(db)

    def state(self) -> dict:
        limits = self.repo.get_limits()
        return {
            "kill_switch": self.repo.get_kill_switch(),
            "master_live_enabled": limits.master_live_enabled,
            "max_daily_loss": limits.max_daily_loss,
            "max_trades_per_day": limits.max_trades_per_day,
            "max_order_qty": limits.max_order_qty,
        }

    def set_kill_switch(self, enabled: bool) -> dict:
        return {"kill_switch": self.repo.set_kill_switch(enabled)}

    def update_limits(self, limits: RiskLimits) -> dict:
        self.repo.update_limits(limits)
        return self.state()
