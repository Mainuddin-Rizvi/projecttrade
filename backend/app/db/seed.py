"""Idempotent seeding.

The legacy system hardcoded a default user ("mobas"), a paper broker account, and
two reference strategies directly in `AppState.__init__`. That is now an explicit,
optional seed gated by `SEED_DEMO`, using a configurable operator id/name. Running
it twice is safe (it no-ops if data already exists).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.db import models as m

logger = get_logger(__name__)

# Reference strategy config (matches the audited 12-Jun-2026 settings shape).
_REFERENCE_CONFIG = {
    "initial_sl_mode": "PERCENT",
    "initial_sl_value": 10,
    "trailing_sl_mode": "POINTS",
    "trailing_sl_every": 1,
    "trailing_sl_by": 1,
    "target_mode": "PERCENT",
    "target_value": 30,
    "profit_trail_mode": "PERCENT",
    "profit_trail_every": 5,
    "profit_lock_mode": "POINTS",
    "profit_lock_by": 1,
    "initial_sl_pct": 10,
    "target_pct": 30,
    "sl_trail_every_points": 1,
    "sl_trail_by_points": 1,
    "profit_lock_every_pct_above_target": 5,
    "profit_lock_by_points": 1,
}


def ensure_singletons(db: Session) -> None:
    """Make sure the single-row risk and scheduler tables exist."""
    if db.get(m.RiskLimitsModel, 1) is None:
        db.add(
            m.RiskLimitsModel(
                id=1,
                max_daily_loss=settings.default_max_daily_loss,
                max_trades_per_day=settings.default_max_trades_per_day,
                max_order_qty=settings.default_max_order_qty,
            )
        )
    if db.get(m.SchedulerConfigModel, 1) is None:
        db.add(
            m.SchedulerConfigModel(
                id=1,
                start_time=settings.market_open_time,
                stop_time=settings.market_close_time,
                weekdays_only=settings.market_weekdays_only,
            )
        )
    if db.get(m.TelegramConfigModel, 1) is None:
        db.add(
            m.TelegramConfigModel(
                id=1,
                channel_username=settings.telegram_default_channel,
                capital=settings.default_capital,
            )
        )
    db.commit()


def seed_demo(db: Session) -> None:
    """Seed the demo operator + paper account + two reference strategies."""
    if not settings.seed_demo:
        logger.info("SEED_DEMO disabled; skipping demo seed.")
        return

    existing_users = db.scalar(select(func.count()).select_from(m.UserModel))
    if existing_users:
        logger.info("Users already present; skipping demo seed.")
        return

    uid = settings.seed_demo_user_id
    db.add(m.UserModel(id=uid, name=settings.seed_demo_user_name, active=True))
    db.add(
        m.BrokerAccountModel(
            id="paper-fyers",
            user_id=uid,
            broker="paper",
            display_name="Paper Fyers",
            paper_enabled=True,
            live_enabled=False,
            connected=True,
        )
    )
    now = datetime.now(timezone.utc)
    db.add(
        m.StrategyModel(
            id="fractal-paper-1",
            user_id=uid,
            name="Williams Fractal Paper",
            strategy_type="williams_fractal_breakout",
            broker_account_id="paper-fyers",
            symbol="NSE:NIFTY",
            timeframe="1m",
            mode="PAPER",
            status="STOPPED",
            capital=settings.default_capital,
            config={**_REFERENCE_CONFIG, "fractal_bars": 2},
            created_at=now,
        )
    )
    db.add(
        m.StrategyModel(
            id="high-break-15m-paper-1",
            user_id=uid,
            name="15m High Break Paper",
            strategy_type="previous_15m_high_break",
            broker_account_id="paper-fyers",
            symbol="NSE:NIFTY",
            timeframe="15m",
            mode="PAPER",
            status="STOPPED",
            capital=settings.default_capital,
            config=dict(_REFERENCE_CONFIG),
            created_at=now,
        )
    )
    db.commit()
    logger.info("Seeded demo operator '%s' with paper account and 2 reference strategies.", uid)
