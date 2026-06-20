"""Market-session scheduler configuration service.

Phase 1 stores and serves the configuration and computes whether the market is
currently open. The auto start/stop side-effects on running strategies are wired
when the live engine lands in Phase 2.
"""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.db.repositories import SchedulerRepository
from app.domain.schemas import SchedulerUpdate

IST = ZoneInfo("Asia/Kolkata")


class SchedulerError(Exception):
    pass


class SchedulerService:
    def __init__(self, db: Session) -> None:
        self.repo = SchedulerRepository(db)

    def status(self) -> dict:
        row = self.repo.get()
        now = datetime.now(IST)
        is_weekday = now.weekday() < 5
        within = row.start_time <= now.strftime("%H:%M") < row.stop_time
        market_open = within and (is_weekday or not row.weekdays_only)
        return {
            "enabled": row.enabled,
            "start_time": row.start_time,
            "stop_time": row.stop_time,
            "weekdays_only": row.weekdays_only,
            "auto_start_paper": row.auto_start_paper,
            "auto_stop_paper": row.auto_stop_paper,
            "market_open_now": market_open,
            "server_time_ist": now.strftime("%Y-%m-%d %H:%M:%S"),
        }

    def update(self, payload: SchedulerUpdate) -> dict:
        if payload.start_time >= payload.stop_time:
            raise SchedulerError("Start time must be before stop time")
        self.repo.update(
            enabled=payload.enabled,
            start_time=payload.start_time,
            stop_time=payload.stop_time,
            weekdays_only=payload.weekdays_only,
            auto_start_paper=payload.auto_start_paper,
            auto_stop_paper=payload.auto_stop_paper,
        )
        return self.status()
