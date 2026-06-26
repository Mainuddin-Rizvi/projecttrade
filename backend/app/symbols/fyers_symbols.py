"""FYERS symbol master — ported verbatim from the legacy module.

Downloads the **public** FYERS symbol CSVs (no auth required) and provides search /
index-option / expiry helpers. Files are cached under `${DATA_DIR}/symbols`. The only
change from the legacy code is sourcing the data dir from central settings.
"""
from __future__ import annotations

import csv
import heapq
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from urllib.request import urlretrieve

from app.core.config import settings

SYMBOL_DIR = Path(settings.data_dir) / "symbols"

FYERS_FILES = {
    "NSE_CM": "https://public.fyers.in/sym_details/NSE_CM.csv",
    "BSE_CM": "https://public.fyers.in/sym_details/BSE_CM.csv",
    "NSE_FO": "https://public.fyers.in/sym_details/NSE_FO.csv",
    "BSE_FO": "https://public.fyers.in/sym_details/BSE_FO.csv",
    "MCX_COM": "https://public.fyers.in/sym_details/MCX_COM.csv",
}

INDEX_UNDERLYINGS = ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "SENSEX", "BANKEX")


@dataclass
class SymbolRecord:
    segment: str
    fyers_symbol: str
    name: str
    exchange: str
    token: str
    lot_size: int | None = None
    tick_size: float | None = None
    expiry: date | None = None
    underlying: str | None = None
    option_type: str | None = None
    strike: float | None = None
    symbol_upper: str = field(init=False, repr=False)
    name_upper: str = field(init=False, repr=False)
    search_words: frozenset[str] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.symbol_upper = self.fyers_symbol.upper()
        self.name_upper = self.name.upper()
        self.search_words = frozenset(
            re.findall(r"[A-Z]+|\d+(?:\.\d+)?", f"{self.symbol_upper} {self.name_upper}")
        )

    def as_dict(self) -> dict:
        return {
            "segment": self.segment,
            "symbol": self.fyers_symbol,
            "name": self.name,
            "exchange": self.exchange,
            "token": self.token,
            "lot_size": self.lot_size,
            "tick_size": self.tick_size,
            "expiry": self.expiry.isoformat() if self.expiry else None,
            "underlying": self.underlying,
            "option_type": self.option_type,
            "strike": self.strike,
        }


def refresh_symbol_master() -> dict:
    SYMBOL_DIR.mkdir(parents=True, exist_ok=True)
    result = {}
    for key, url in FYERS_FILES.items():
        target = SYMBOL_DIR / f"{key}.csv"
        urlretrieve(url, target)
        result[key] = str(target)
    load_segment.cache_clear()
    return result


def ensure_symbol_files() -> None:
    SYMBOL_DIR.mkdir(parents=True, exist_ok=True)
    missing = [key for key in FYERS_FILES if not (SYMBOL_DIR / f"{key}.csv").exists()]
    if missing:
        refresh_symbol_master()


def _parse_date(value: str) -> date | None:
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return None


def _parse_epoch_date(value: str) -> date | None:
    try:
        numeric = int(float((value or "").strip()))
    except (TypeError, ValueError):
        return None
    if numeric <= 0:
        return None
    try:
        return datetime.fromtimestamp(numeric).date()
    except (OSError, OverflowError, ValueError):
        return None


def _to_int(value: str) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _to_float(value: str) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _read_rows(segment: str) -> list[list[str]]:
    ensure_symbol_files()
    path = SYMBOL_DIR / f"{segment}.csv"
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", errors="ignore", newline="") as handle:
        return [row for row in csv.reader(handle) if row]


_EXCHANGE_PREFIXES = ("NSE:", "BSE:", "MCX:")


def _detect_fyers_symbol(row: list[str]) -> str:
    for value in row:
        if ":" in value and any(prefix in value for prefix in _EXCHANGE_PREFIXES):
            return value.strip()
    return ""


def _detect_expiry(row: list[str]) -> date | None:
    for value in row:
        parsed = _parse_date(value)
        if parsed:
            return parsed
    return None


def _detect_underlying(symbol: str, name: str) -> str | None:
    text = f"{symbol} {name}".upper()
    for underlying in INDEX_UNDERLYINGS:
        if underlying in text:
            return underlying
    return None


def _detect_option_type(symbol: str, name: str) -> str | None:
    text = f"{symbol} {name}".upper()
    if re.search(r"(CE|CALL)\b", text) or text.endswith("CE"):
        return "CE"
    if re.search(r"(PE|PUT)\b", text) or text.endswith("PE"):
        return "PE"
    return None


def _detect_strike(row: list[str], symbol: str, option_type: str | None) -> float | None:
    if not option_type:
        return None
    text = " ".join(row + [symbol]).upper()
    patterns = [rf"(\d+(?:\.\d+)?)\s*{option_type}\b", rf"{option_type}\s*(\d+(?:\.\d+)?)\b"]
    for pattern in patterns:
        matches = re.findall(pattern, text)
        if matches:
            numeric = _to_float(matches[-1])
            if numeric and numeric > 0:
                return numeric
    candidates = [_to_float(value) for value in row]
    candidates = [value for value in candidates if value and value >= 100]
    return candidates[-1] if candidates else None


def _record_from_row(segment: str, row: list[str]) -> SymbolRecord | None:
    symbol = _detect_fyers_symbol(row)
    if not symbol:
        return None
    exchange = symbol.split(":", 1)[0]
    name = row[1].strip() if len(row) > 1 else symbol
    token = row[0].strip() if row else ""
    lot_size = _to_int(row[3]) if len(row) > 3 else None
    tick_size = _to_float(row[4]) if len(row) > 4 else None

    expiry = underlying = option_type = strike = None
    if segment.endswith("_FO"):
        expiry = _parse_epoch_date(row[8]) if len(row) > 8 else None
        if expiry is None:
            expiry = _detect_expiry(row)
        underlying = row[13].strip().upper() if len(row) > 13 and row[13].strip() else None
        if not underlying:
            underlying = _detect_underlying(symbol, name)
        option_type = row[16].strip().upper() if len(row) > 16 and row[16].strip() else None
        if option_type not in {"CE", "PE"}:
            option_type = _detect_option_type(symbol, name)
        strike = _to_float(row[15]) if len(row) > 15 else None
        if strike is None or strike <= 0:
            strike = _detect_strike(row, symbol, option_type)

    return SymbolRecord(
        segment=segment, fyers_symbol=symbol, name=name, exchange=exchange, token=token,
        lot_size=lot_size, tick_size=tick_size, expiry=expiry, underlying=underlying,
        option_type=option_type, strike=strike,
    )


@lru_cache(maxsize=4)
def load_segment(segment: str) -> list[SymbolRecord]:
    rows = _read_rows(segment)
    records = [_record_from_row(segment, row) for row in rows]
    return [record for record in records if record is not None]


def list_stocks(exchange: str = "ALL", limit: int = 5000) -> list[dict]:
    segments = []
    exchange = exchange.upper()
    if exchange in {"ALL", "NSE"}:
        segments.append("NSE_CM")
    if exchange in {"ALL", "BSE"}:
        segments.append("BSE_CM")
    records: list[SymbolRecord] = []
    for segment in segments:
        records.extend(load_segment(segment))
    return [record.as_dict() for record in records[:limit]]


def search_symbols(query, limit=50, exchange="ALL", underlying="ALL", expiry=None, asset_type="ALL") -> list[dict]:
    query = query.upper().strip()
    if not query:
        return []
    exchange = exchange.upper()
    underlying = underlying.upper()
    asset_type = asset_type.upper()
    expiry_date = _parse_date(expiry or "")
    segments = []
    if exchange in {"ALL", "NSE"}:
        if asset_type in {"ALL", "STOCK"}:
            segments.append("NSE_CM")
        if asset_type in {"ALL", "OPTION"}:
            segments.append("NSE_FO")
    if exchange in {"ALL", "BSE"}:
        if asset_type in {"ALL", "STOCK"}:
            segments.append("BSE_CM")
        if asset_type in {"ALL", "OPTION"}:
            segments.append("BSE_FO")
    if exchange in {"ALL", "MCX"} and asset_type in {"ALL", "COMMODITY", "FUTURE", "OPTION"}:
        segments.append("MCX_COM")
    records: list[SymbolRecord] = []
    for segment in segments:
        records.extend(load_segment(segment))
    query_tokens = query.split()
    matched = []
    for record in records:
        token_match = all(
            token in record.search_words if token.isalpha()
            else any(token in word for word in record.search_words)
            for token in query_tokens
        )
        if not token_match:
            continue
        if underlying != "ALL" and record.underlying != underlying:
            continue
        if expiry_date is not None and record.expiry != expiry_date:
            continue
        matched.append(record)
    selected = heapq.nsmallest(
        limit, matched,
        key=lambda record: (
            record.expiry is not None and record.expiry < date.today(),
            record.expiry or date.max,
            not record.symbol_upper.endswith(query),
            not record.name_upper.startswith(query),
            record.strike or 0,
            record.name_upper,
        ),
    )
    return [record.as_dict() for record in selected]


def index_options(underlying="ALL", expiry=None, query="", limit=10000) -> list[dict]:
    underlying = underlying.upper()
    query = query.upper().strip()
    requested_expiry = _parse_date(expiry or "")
    records = []
    for segment in ("NSE_FO", "BSE_FO"):
        for record in load_segment(segment):
            if not record.option_type or not record.expiry or not record.underlying:
                continue
            if underlying != "ALL" and record.underlying != underlying:
                continue
            if record.expiry < date.today():
                continue
            if requested_expiry and record.expiry != requested_expiry:
                continue
            if query and query not in record.fyers_symbol.upper() and query not in record.name.upper():
                continue
            records.append(record)
    if not records:
        return []
    selected = records
    if requested_expiry is None:
        expiries = sorted({record.expiry for record in records if record.expiry})
        current_expiry = expiries[0]
        selected = [record for record in records if record.expiry == current_expiry]
    selected.sort(key=lambda item: (item.underlying or "", item.strike or 0, item.option_type or ""))
    return [record.as_dict() for record in selected[:limit]]


def current_week_index_options(underlying="ALL", limit=10000) -> list[dict]:
    return index_options(underlying=underlying, limit=limit)


def index_option_expiries(underlying="ALL") -> list[dict]:
    underlying = underlying.upper()
    counts: dict[tuple[str, date], int] = {}
    for segment in ("NSE_FO", "BSE_FO"):
        for record in load_segment(segment):
            if not record.option_type or not record.expiry or not record.underlying:
                continue
            if underlying != "ALL" and record.underlying != underlying:
                continue
            key = (record.underlying, record.expiry)
            counts[key] = counts.get(key, 0) + 1
    rows = [
        {
            "underlying": item_underlying,
            "expiry": item_expiry.isoformat(),
            "contracts": count,
            "is_future_or_today": item_expiry >= date.today(),
        }
        for (item_underlying, item_expiry), count in counts.items()
    ]
    rows.sort(key=lambda item: (item["underlying"], item["expiry"]))
    return rows


def symbol_status() -> dict:
    SYMBOL_DIR.mkdir(parents=True, exist_ok=True)
    files = {}
    for key in FYERS_FILES:
        path = SYMBOL_DIR / f"{key}.csv"
        files[key] = {"exists": path.exists(), "path": str(path), "size": path.stat().st_size if path.exists() else 0}
    return {"files": files}
