import { useState } from "react";
import { Download } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useAudit } from "@/lib/queries";
import { formatINR, cn } from "@/lib/utils";
import { api } from "@/lib/api";
import type { AuditGroupRow } from "@/lib/types";

const LEVELS = [
  { key: "combined", label: "Combined" },
  { key: "strategy", label: "By strategy" },
  { key: "symbol", label: "By symbol" },
];

function GroupTable({ rows, keyName }: { rows: AuditGroupRow[]; keyName: "strategy" | "symbol" }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>{keyName === "strategy" ? "Strategy" : "Symbol"}</TableHead>
          <TableHead className="text-right">Trades</TableHead>
          <TableHead className="text-right">Stored Net</TableHead>
          <TableHead className="text-right">Recalc Net</TableHead>
          <TableHead className="text-right">Diff</TableHead>
          <TableHead className="text-right">Mismatches</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((r, i) => (
          <TableRow key={i}>
            <TableCell className="text-xs">{r[keyName]}</TableCell>
            <TableCell className="text-right tabular">{r.trades}</TableCell>
            <TableCell className={cn("text-right tabular", r.stored_net_pnl >= 0 ? "text-success" : "text-destructive")}>{formatINR(r.stored_net_pnl)}</TableCell>
            <TableCell className="text-right tabular">{formatINR(r.recalc_net_pnl)}</TableCell>
            <TableCell className="text-right tabular">{formatINR(r.pnl_difference)}</TableCell>
            <TableCell className="text-right">
              {r.mismatches > 0 ? <Badge variant="destructive">{r.mismatches}</Badge> : <Badge variant="success">0</Badge>}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export default function AuditPage() {
  const [level, setLevel] = useState("combined");
  const { data } = useAudit(level);
  const c = data?.combined;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Audit & Reports"
        description="Reconcile stored P&L against recalculated P&L. Export to xlsx / csv."
        actions={
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={() => window.open(`${api.defaults.baseURL}/audit/report.csv`, "_blank")}>
              <Download className="h-4 w-4" /> CSV
            </Button>
            <Button variant="outline" size="sm" onClick={() => window.open(`${api.defaults.baseURL}/audit/report.xlsx`, "_blank")}>
              <Download className="h-4 w-4" /> XLSX
            </Button>
          </div>
        }
      />

      {c && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Trades</div><div className="text-xl font-semibold tabular">{c.trades}</div></div>
          <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Stored Net</div><div className={cn("text-xl font-semibold tabular", c.stored_net_pnl >= 0 ? "text-success" : "text-destructive")}>{formatINR(c.stored_net_pnl)}</div></div>
          <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Recalc Net</div><div className="text-xl font-semibold tabular">{formatINR(c.recalc_net_pnl)}</div></div>
          <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Mismatches</div><div className={cn("text-xl font-semibold tabular", c.mismatches > 0 ? "text-destructive" : "text-success")}>{c.mismatches}</div></div>
        </div>
      )}

      <div className="flex gap-2">
        {LEVELS.map((l) => (
          <Button key={l.key} variant={level === l.key ? "default" : "outline"} size="sm" onClick={() => setLevel(l.key)}>
            {l.label}
          </Button>
        ))}
      </div>

      <Card>
        <CardHeader><CardTitle>Reconciliation</CardTitle></CardHeader>
        <CardContent className="p-0">
          {level === "combined" && data?.by_strategy && (
            <>
              <div className="px-4 pt-3 text-xs font-semibold uppercase text-muted-foreground">By strategy</div>
              <GroupTable rows={data.by_strategy} keyName="strategy" />
              <div className="px-4 pt-3 text-xs font-semibold uppercase text-muted-foreground">By symbol</div>
              <GroupTable rows={data.by_symbol ?? []} keyName="symbol" />
            </>
          )}
          {level === "strategy" && <GroupTable rows={data?.rows ?? []} keyName="strategy" />}
          {level === "symbol" && <GroupTable rows={data?.rows ?? []} keyName="symbol" />}
        </CardContent>
      </Card>
    </div>
  );
}
