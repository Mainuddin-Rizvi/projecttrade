import { useMemo, useState } from "react";
import { Download, FlaskConical } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useStrategies, useBacktestRun } from "@/lib/queries";
import { formatINR, formatNumber, cn } from "@/lib/utils";
import { api } from "@/lib/api";

function Stat({ label, value, tone }: { label: string; value: React.ReactNode; tone?: "pos" | "neg" }) {
  return (
    <div className="rounded-md border p-3">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className={cn("text-lg font-semibold tabular", tone === "pos" && "text-success", tone === "neg" && "text-destructive")}>{value}</div>
    </div>
  );
}

export default function BacktestPage() {
  const { data: strategies = [] } = useStrategies();
  const run = useBacktestRun();
  const templates = useMemo(() => strategies.filter((s) => s.strategy_type !== "multi_condition_builder"), [strategies]);

  const [strategyId, setStrategyId] = useState("");
  const [symbol, setSymbol] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");

  const result = run.data;

  const submit = () => {
    if (!strategyId || !from || !to) return;
    run.mutate({ strategy_id: strategyId, symbol: symbol || undefined, date_from: from, date_to: to });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Backtest"
        description="Replay a strategy over FYERS historical candles (5-second for recent ranges)."
      />

      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2"><FlaskConical className="h-4 w-4" /> Run</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="grid gap-1.5">
              <Label>Strategy</Label>
              <Select value={strategyId} onValueChange={setStrategyId}>
                <SelectTrigger><SelectValue placeholder="Select strategy" /></SelectTrigger>
                <SelectContent>
                  {templates.map((s) => <SelectItem key={s.id} value={s.id}>{s.name}{s.symbol ? ` · ${s.symbol}` : ""}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-1.5">
              <Label>Symbol override</Label>
              <Input placeholder="(optional) NSE:…" value={symbol} onChange={(e) => setSymbol(e.target.value)} />
            </div>
            <div className="grid gap-1.5">
              <Label>From</Label>
              <Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
            </div>
            <div className="grid gap-1.5">
              <Label>To</Label>
              <Input type="date" value={to} onChange={(e) => setTo(e.target.value)} />
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Button onClick={submit} disabled={run.isPending || !strategyId || !from || !to}>
              {run.isPending ? "Running…" : "Run Backtest"}
            </Button>
            <p className="text-xs text-muted-foreground">Historical data requires a FYERS session (Brokers → Reconnect FYERS).</p>
          </div>
        </CardContent>
      </Card>

      {result && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>{result.strategy_name} · {result.symbol}</CardTitle>
            <Button variant="outline" size="sm" onClick={() => window.open(`${api.defaults.baseURL}/backtests/${result.backtest_id}/trades.csv`, "_blank")}>
              <Download className="h-4 w-4" /> CSV
            </Button>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <Stat label="Trades" value={result.total_trades} />
              <Stat label="Win rate" value={`${result.win_rate}%`} />
              <Stat label="Net P&L" value={formatINR(result.net_pnl)} tone={result.net_pnl >= 0 ? "pos" : "neg"} />
              <Stat label="Return" value={`${result.return_pct}%`} tone={result.return_pct >= 0 ? "pos" : "neg"} />
              <Stat label="Max DD" value={formatINR(result.max_drawdown)} />
              <Stat label="Profit factor" value={result.profit_factor ?? "—"} />
            </div>
            <Badge variant="muted">{result.execution_accuracy}</Badge>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>#</TableHead><TableHead>Entry</TableHead><TableHead>Exit</TableHead>
                  <TableHead className="text-right">Entry ₹</TableHead><TableHead className="text-right">Exit ₹</TableHead>
                  <TableHead className="text-right">Qty</TableHead><TableHead className="text-right">Net P&L</TableHead><TableHead>Reason</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {result.trades.slice(0, 200).map((t, i) => {
                  const pnl = Number(t.pnl);
                  return (
                    <TableRow key={i}>
                      <TableCell>{String(t.trade_no)}</TableCell>
                      <TableCell className="text-xs">{String(t.entry_time)}</TableCell>
                      <TableCell className="text-xs">{String(t.exit_time)}</TableCell>
                      <TableCell className="text-right tabular">{formatNumber(Number(t.entry_price))}</TableCell>
                      <TableCell className="text-right tabular">{formatNumber(Number(t.exit_price))}</TableCell>
                      <TableCell className="text-right tabular">{String(t.qty)}</TableCell>
                      <TableCell className={cn("text-right tabular", pnl > 0 ? "text-success" : pnl < 0 ? "text-destructive" : "")}>{formatINR(pnl)}</TableCell>
                      <TableCell className="text-xs text-muted-foreground">{String(t.exit_reason)}</TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
