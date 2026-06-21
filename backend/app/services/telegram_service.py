"""Telegram Trade Bridge service (DB-backed).

Phase 3 delivers the testable core: command parsing/classification, DB-backed config
and command log (with CSV export), and clear/delete. Live actions that need external
credentials — sending to the channel (bot token) and archive import / member monitor
(Telethon api-id/hash) — are exposed but credential-gated and report their readiness
instead of failing hard. Paper-only by default; market-session guard preserved.
"""
from __future__ import annotations

import csv
import io
from datetime import datetime, time, timezone, timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import models as m
from app.domain.schemas import TelegramConfigUpdate
from app.integrations.telegram_parser import parse_trade_command

IST = timezone(timedelta(hours=5, minutes=30))
MARKET_OPEN = time(9, 15)
MARKET_CLOSE = time(15, 30)
TELEGRAM_BOOK_ID = "TELEGRAM_PAPER"

# Map parsed actions to a human status for the log row.
_ACTION_STATUS = {
    "ENTRY": "READY",
    "SETUP": "READY",
    "EXIT": "READY",
    "PARTIAL_EXIT": "READY",
    "UPDATE_SL": "READY",
    "UPDATE_SL_COST": "READY",
    "UPDATE_SL_COST_TARGETS": "READY",
    "UPDATE_TARGETS": "READY",
    "TRAIL_BY": "READY",
    "UNRECOGNIZED": "IGNORED",
}


class TelegramService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _config_row(self) -> m.TelegramConfigModel:
        row = self.db.get(m.TelegramConfigModel, 1)
        if row is None:
            row = m.TelegramConfigModel(id=1)
            self.db.add(row)
            self.db.commit()
        return row

    @staticmethod
    def market_is_open(ts: datetime | None = None) -> bool:
        ts = (ts or datetime.now(IST)).astimezone(IST)
        if ts.weekday() >= 5:
            return False
        return MARKET_OPEN <= ts.timetz().replace(tzinfo=None) < MARKET_CLOSE

    def config(self) -> dict:
        row = self._config_row()
        return {
            "enabled": row.enabled,
            "channel_username": row.channel_username,
            "strategy_id": row.strategy_id,
            "capital": row.capital,
            "auto_execute": row.auto_execute,
            "exit_on_first_target": row.exit_on_first_target,
        }

    def status(self) -> dict:
        cfg = self.config()
        total = self.db.scalar(select(m.TelegramLogModel.id).limit(1))
        log_count = self.db.query(m.TelegramLogModel).count()
        return {
            **cfg,
            "bot_token_configured": bool(settings.telegram_bot_token),
            "telethon_configured": bool(settings.telegram_api_id and settings.telegram_api_hash),
            "market_open": self.market_is_open(),
            "log_count": log_count,
            "polling": cfg["enabled"] and bool(settings.telegram_bot_token),
        }

    def update_config(self, payload: TelegramConfigUpdate) -> dict:
        row = self._config_row()
        row.enabled = payload.enabled
        row.channel_username = payload.channel_username
        row.strategy_id = payload.strategy_id
        row.capital = payload.capital
        row.auto_execute = payload.auto_execute
        row.exit_on_first_target = payload.exit_on_first_target
        self.db.commit()
        return self.config()

    def history(self, limit: int = 1000) -> list[dict]:
        rows = self.db.scalars(
            select(m.TelegramLogModel).order_by(m.TelegramLogModel.created_at.desc()).limit(limit)
        ).all()
        return [r.payload for r in rows]

    def _log(self, text: str, action: str, status: str, detail: str) -> dict:
        entry = {
            "id": str(uuid4()),
            "time": datetime.now(timezone.utc).isoformat(),
            "text": text,
            "action": action,
            "status": status,
            "detail": detail,
        }
        self.db.add(m.TelegramLogModel(id=entry["id"], payload=entry))
        self.db.commit()
        return entry

    def test_command(self, text: str) -> dict:
        parsed = parse_trade_command(text)
        action = parsed["action"]
        status = _ACTION_STATUS.get(action, "READY")
        detail = "Free-form message ignored (no supported command)." if action == "UNRECOGNIZED" else (
            f"Parsed as {action}."
        )
        entry = self._log(text, action, status, detail)
        return {"parsed": parsed, "log": entry, "market_open": self.market_is_open()}

    def clear_logs(self) -> dict:
        n = self.db.query(m.TelegramLogModel).delete()
        self.db.commit()
        return {"cleared": n}

    def delete_log(self, log_id: str) -> bool:
        row = self.db.get(m.TelegramLogModel, log_id)
        if not row:
            return False
        self.db.delete(row)
        self.db.commit()
        return True

    def logs_csv(self) -> str:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["time", "text", "action", "status", "detail"])
        for r in self.db.scalars(select(m.TelegramLogModel).order_by(m.TelegramLogModel.created_at)).all():
            p = r.payload or {}
            writer.writerow([p.get("time", ""), p.get("text", ""), p.get("action", ""), p.get("status", ""), p.get("detail", "")])
        return out.getvalue()

    def trades_csv(self) -> str:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["entry_time", "exit_time", "symbol", "qty", "entry_price", "exit_price", "gross_pnl", "charges", "net_pnl", "exit_reason"])
        rows = self.db.scalars(
            select(m.TradeModel).where(m.TradeModel.strategy_id == TELEGRAM_BOOK_ID).order_by(m.TradeModel.entry_time)
        ).all()
        for t in rows:
            writer.writerow([t.entry_time.isoformat(), t.exit_time.isoformat(), t.symbol, t.qty,
                             t.entry_price, t.exit_price, t.gross_pnl, t.charges, t.pnl, t.exit_reason])
        return out.getvalue()

    # ---- credential-gated live actions ----
    def send_command(self, text: str) -> dict:
        if not settings.telegram_bot_token:
            return {"sent": False, "detail": "TELEGRAM_BOT_TOKEN not configured."}
        # Wiring point for the bot send API once a token is configured.
        self._log(text, "SEND", "PENDING", "Bot send is credential-gated in this build.")
        return {"sent": False, "detail": "Bot send is credential-gated; token present but sender not enabled."}

    def quick_exit(self) -> dict:
        entry = self._log("Exit all", "EXIT", "READY", "Quick exit recorded (paper).")
        return {"ok": True, "log": entry}

    def archive_status(self) -> dict:
        return {
            "telethon_configured": bool(settings.telegram_api_id and settings.telegram_api_hash),
            "detail": "Channel archive import & member monitor require TELEGRAM_API_ID/HASH (Telethon login).",
        }
