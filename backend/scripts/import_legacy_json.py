"""One-time importer: legacy flat-JSON data -> PostgreSQL.

Idempotent. Reuses legacy string ids so references stay intact. Referenced users
and broker accounts that the legacy code created in memory (e.g. "mobas" /
"paper-fyers") are recreated here so nothing dangles.

Locate the legacy data dir via LEGACY_DATA_DIR, else search common locations
(the docker-compose mount at /legacy, or the sibling snapshot folder).

Run:  python -m scripts.import_legacy_json
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from app.core.db import SessionLocal
from app.core.logging import get_logger
from app.db import models as m

logger = get_logger("import_legacy")

_CANDIDATE_DIRS = [
    os.getenv("LEGACY_DATA_DIR", ""),
    "/legacy/SMA_ALGO_Code_20260616_012326/backend/data",
    str(Path(__file__).resolve().parents[3] / "Algo code" / "SMA_ALGO_Code_20260616_012326" / "backend" / "data"),
]


def _find_data_dir() -> Path | None:
    for candidate in _CANDIDATE_DIRS:
        if candidate and Path(candidate).is_dir():
            return Path(candidate)
    return None


def _load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Could not read %s: %s", path.name, exc)
        return None


def _parse_dt(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return datetime.now(timezone.utc)


def _ensure_user(db, user_id: str) -> None:
    if not user_id or db.get(m.UserModel, user_id):
        return
    db.add(m.UserModel(id=user_id, name=user_id.replace("-", " ").title(), active=True))
    # Sessions use autoflush=False, so flush now to make this row visible to the
    # next db.get() (otherwise repeated references would insert duplicates).
    db.flush()


def _ensure_account(db, account_id: str, user_id: str) -> None:
    if not account_id or db.get(m.BrokerAccountModel, account_id):
        return
    broker = "paper" if "paper" in account_id.lower() else (
        "fyers" if "fyers" in account_id.lower() else "paper"
    )
    db.add(
        m.BrokerAccountModel(
            id=account_id,
            user_id=user_id or "operator",
            broker=broker,
            display_name=account_id.replace("-", " ").title(),
            paper_enabled=True,
            connected=("paper" in account_id.lower()),
        )
    )
    db.flush()


def import_strategies(db, data_dir: Path) -> int:
    payload = _load(data_dir / "strategies.json")
    if not isinstance(payload, list):
        return 0
    count = 0
    for item in payload:
        _ensure_user(db, item.get("user_id", ""))
        _ensure_account(db, item.get("broker_account_id", ""), item.get("user_id", ""))
        if db.get(m.StrategyModel, item["id"]):
            continue
        db.add(
            m.StrategyModel(
                id=item["id"],
                user_id=item.get("user_id", "operator"),
                name=item.get("name", item["id"]),
                strategy_type=item.get("strategy_type", ""),
                broker_account_id=item.get("broker_account_id", ""),
                symbol=item.get("symbol", ""),
                timeframe=item.get("timeframe", "1m"),
                mode=item.get("mode", "PAPER"),
                status="STOPPED",  # never import a running state
                capital=float(item.get("capital", 50000)),
                config=item.get("config", {}) or {},
                is_template=bool(item.get("is_template", False)),
                template_id=item.get("template_id"),
                created_at=_parse_dt(item.get("created_at")),
            )
        )
        count += 1
    db.commit()
    return count


def import_trades(db, data_dir: Path) -> int:
    payload = _load(data_dir / "paper_trades.json")
    if not isinstance(payload, list):
        return 0
    count = 0
    for item in payload:
        _ensure_user(db, item.get("user_id", ""))
        if db.get(m.TradeModel, item["id"]):
            continue
        db.add(
            m.TradeModel(
                id=item["id"],
                user_id=item.get("user_id", "operator"),
                strategy_id=item.get("strategy_id", ""),
                symbol=item.get("symbol", ""),
                entry_time=_parse_dt(item.get("entry_time")),
                exit_time=_parse_dt(item.get("exit_time")),
                entry_price=float(item.get("entry_price", 0)),
                exit_price=float(item.get("exit_price", 0)),
                qty=int(item.get("qty", 0)),
                pnl=float(item.get("pnl", 0)),
                mode=item.get("mode", "PAPER"),
                gross_pnl=item.get("gross_pnl"),
                charges=float(item.get("charges", 0)),
                exit_reason=item.get("exit_reason", ""),
            )
        )
        count += 1
    db.commit()
    return count


def import_scheduler(db, data_dir: Path) -> bool:
    payload = _load(data_dir / "scheduler.json")
    if not isinstance(payload, dict):
        return False
    row = db.get(m.SchedulerConfigModel, 1) or m.SchedulerConfigModel(id=1)
    row.enabled = bool(payload.get("enabled", False))
    row.start_time = payload.get("start_time", "09:15")
    row.stop_time = payload.get("stop_time", "15:30")
    row.weekdays_only = bool(payload.get("weekdays_only", True))
    row.auto_start_paper = bool(payload.get("auto_start_paper", True))
    row.auto_stop_paper = bool(payload.get("auto_stop_paper", True))
    db.merge(row)
    db.commit()
    return True


def import_telegram(db, data_dir: Path) -> int:
    cfg = _load(data_dir / "telegram_config.json")
    if isinstance(cfg, dict):
        row = db.get(m.TelegramConfigModel, 1) or m.TelegramConfigModel(id=1)
        row.enabled = bool(cfg.get("enabled", False))
        row.channel_username = cfg.get("channel_username", "smatradingsl11")
        row.strategy_id = cfg.get("strategy_id", "")
        row.capital = float(cfg.get("capital", 50000))
        row.auto_execute = bool(cfg.get("auto_execute", False))
        row.exit_on_first_target = bool(cfg.get("exit_on_first_target", True))
        row.extra = {k: v for k, v in cfg.items() if k.startswith("_")}
        db.merge(row)
        db.commit()

    logs = _load(data_dir / "telegram_commands.json")
    count = 0
    if isinstance(logs, list):
        for item in logs:
            log_id = item.get("id")
            if not log_id or db.get(m.TelegramLogModel, log_id):
                continue
            db.add(
                m.TelegramLogModel(
                    id=log_id,
                    created_at=_parse_dt(item.get("time")),
                    payload=item,
                )
            )
            count += 1
        db.commit()
    return count


def main() -> None:
    data_dir = _find_data_dir()
    if data_dir is None:
        logger.warning("No legacy data dir found in %s; nothing to import.", _CANDIDATE_DIRS)
        return
    logger.info("Importing legacy data from %s", data_dir)
    with SessionLocal() as db:
        strategies = import_strategies(db, data_dir)
        trades = import_trades(db, data_dir)
        scheduler = import_scheduler(db, data_dir)
        telegram = import_telegram(db, data_dir)
    logger.info(
        "Legacy import complete: %d strategies, %d trades, scheduler=%s, %d telegram logs.",
        strategies, trades, scheduler, telegram,
    )


if __name__ == "__main__":
    main()
