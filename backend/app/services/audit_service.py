"""Audit & Reports service.

Reconciles **stored** trade P&L against **recalculated** P&L (recomputed from
entry/exit/qty/charges) at trade / strategy / symbol / combined level, and exports
the result as xlsx (openpyxl) or csv. This is fully offline — it reads the `trades`
table — and flags any row where stored and recalculated net P&L diverge.

Note: the legacy "FYERS 5-second modeled" reconstruction needs the original 5s
history + report JSONs and is not reproducible here; this audit reconciles what is
stored, which is the durable correctness check.
"""
from __future__ import annotations

import csv
import io
from datetime import timezone, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m

IST = timezone(timedelta(hours=5, minutes=30))


def _ist(dt) -> str:
    return dt.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S") if dt else ""


class AuditService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _trade_rows(self) -> list[dict]:
        strategies = {s.id: s for s in self.db.scalars(select(m.StrategyModel)).all()}
        rows = []
        for i, t in enumerate(self.db.scalars(select(m.TradeModel).order_by(m.TradeModel.entry_time)).all(), start=1):
            recalc_gross = round((t.exit_price - t.entry_price) * t.qty, 2)
            stored_gross = t.gross_pnl if t.gross_pnl is not None else recalc_gross
            recalc_net = round(recalc_gross - (t.charges or 0), 2)
            diff = round(t.pnl - recalc_net, 2)
            s = strategies.get(t.strategy_id)
            rows.append({
                "strategy": s.name if s else t.strategy_id,
                "strategy_id": t.strategy_id,
                "symbol": t.symbol,
                "trade_no": i,
                "entry_time_ist": _ist(t.entry_time),
                "exit_time_ist": _ist(t.exit_time),
                "entry_price": t.entry_price,
                "exit_price": t.exit_price,
                "qty": t.qty,
                "stored_gross_pnl": round(stored_gross, 2),
                "recalc_gross_pnl": recalc_gross,
                "stored_charges": round(t.charges or 0, 2),
                "stored_net_pnl": round(t.pnl, 2),
                "recalc_net_pnl": recalc_net,
                "pnl_difference": diff,
                "audit_result": "OK" if abs(diff) < 0.01 else "MISMATCH",
                "exit_reason": t.exit_reason,
            })
        return rows

    @staticmethod
    def _group(rows: list[dict], key: str) -> list[dict]:
        groups: dict[str, dict] = {}
        for r in rows:
            g = groups.setdefault(r[key], {key: r[key], "trades": 0, "stored_net_pnl": 0.0,
                                           "recalc_net_pnl": 0.0, "pnl_difference": 0.0, "mismatches": 0})
            g["trades"] += 1
            g["stored_net_pnl"] = round(g["stored_net_pnl"] + r["stored_net_pnl"], 2)
            g["recalc_net_pnl"] = round(g["recalc_net_pnl"] + r["recalc_net_pnl"], 2)
            g["pnl_difference"] = round(g["pnl_difference"] + r["pnl_difference"], 2)
            g["mismatches"] += 1 if r["audit_result"] == "MISMATCH" else 0
        return sorted(groups.values(), key=lambda x: x[key])

    def summary(self, level: str = "combined") -> dict:
        rows = self._trade_rows()
        combined = {
            "trades": len(rows),
            "stored_net_pnl": round(sum(r["stored_net_pnl"] for r in rows), 2),
            "recalc_net_pnl": round(sum(r["recalc_net_pnl"] for r in rows), 2),
            "pnl_difference": round(sum(r["pnl_difference"] for r in rows), 2),
            "mismatches": sum(1 for r in rows if r["audit_result"] == "MISMATCH"),
        }
        if level == "trade":
            return {"level": "trade", "rows": rows, "combined": combined}
        if level == "symbol":
            return {"level": "symbol", "rows": self._group(rows, "symbol"), "combined": combined}
        if level == "strategy":
            return {"level": "strategy", "rows": self._group(rows, "strategy"), "combined": combined}
        return {
            "level": "combined",
            "by_strategy": self._group(rows, "strategy"),
            "by_symbol": self._group(rows, "symbol"),
            "combined": combined,
        }

    def report_csv(self) -> str:
        rows = self._trade_rows()
        out = io.StringIO()
        if not rows:
            return ""
        writer = csv.DictWriter(out, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        return out.getvalue()

    def report_xlsx(self) -> bytes:
        from openpyxl import Workbook

        rows = self._trade_rows()
        wb = Workbook()

        # Summary sheet
        ws = wb.active
        ws.title = "Summary"
        s = self.summary("combined")
        ws.append(["Audit Summary"])
        ws.append(["Total trades", s["combined"]["trades"]])
        ws.append(["Stored net P&L", s["combined"]["stored_net_pnl"]])
        ws.append(["Recalculated net P&L", s["combined"]["recalc_net_pnl"]])
        ws.append(["P&L difference", s["combined"]["pnl_difference"]])
        ws.append(["Mismatches", s["combined"]["mismatches"]])

        def _sheet(title, grouped, key):
            w = wb.create_sheet(title)
            w.append([key, "Trades", "Stored Net", "Recalc Net", "Diff", "Mismatches"])
            for g in grouped:
                w.append([g[key], g["trades"], g["stored_net_pnl"], g["recalc_net_pnl"], g["pnl_difference"], g["mismatches"]])

        _sheet("By Strategy", s["by_strategy"], "strategy")
        _sheet("By Symbol", s["by_symbol"], "symbol")

        wt = wb.create_sheet("Trade Level")
        if rows:
            wt.append(list(rows[0].keys()))
            for r in rows:
                wt.append(list(r.values()))

        buffer = io.BytesIO()
        wb.save(buffer)
        return buffer.getvalue()
