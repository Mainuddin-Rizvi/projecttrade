import { Activity, TrendingUp, ScrollText, Layers, ShieldAlert } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useSummary, useStrategyMetrics, useTrades } from "@/lib/queries";
import { formatINR, formatNumber, cn } from "@/lib/utils";

function StatCard({ title, value, icon: Icon, hint, tone }: {
  title: string; value: React.ReactNode; icon: typeof Activity; hint?: string;
  tone?: "pos" | "neg";
}) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
        <Icon className="h-4 w-4 text-muted-foreground" />
      </CardHeader>
      <CardContent>
        <div className={cn("text-2xl font-semibold tabular", tone === "pos" && "text-success", tone === "neg" && "text-destructive")}>
          {value}
        </div>
        {hint && <p className="mt-1 text-xs text-muted-foreground">{hint}</p>}
      </CardContent>
    </Card>
  );
}

export default function DashboardPage() {
  const { data: summary } = useSummary();
  const { data: metrics = [] } = useStrategyMetrics();
  const { data: trades = [] } = useTrades();

  const todayPnl = metrics.reduce((s, m) => s + m.today_pnl, 0);
  const cumulativePnl = metrics.reduce((s, m) => s + m.cumulative_pnl, 0);
  const running = metrics.filter((m) => m.status === "RUNNING").length;
  const recent = [...trades].reverse().slice(0, 10);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard"
        description="Live overview of strategies, P&L and system status."
        actions={
          summary?.kill_switch ? (
            <Badge variant="destructive"><ShieldAlert className="mr-1 h-3 w-3" /> Kill switch ON</Badge>
          ) : (
            <Badge variant="success">Operational</Badge>
          )
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard title="Today P&L" value={formatINR(todayPnl)} icon={TrendingUp} tone={todayPnl >= 0 ? "pos" : "neg"} hint="Across deployments (today)" />
        <StatCard title="Cumulative P&L" value={formatINR(cumulativePnl)} icon={Activity} tone={cumulativePnl >= 0 ? "pos" : "neg"} hint="All recorded trades" />
        <StatCard title="Running" value={`${running} / ${metrics.length}`} icon={Layers} hint="Active deployments" />
        <StatCard title="Trades" value={summary?.trades ?? "…"} icon={ScrollText} hint={`${summary?.strategies ?? 0} strategies · ${summary?.brokers ?? 0} brokers`} />
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader><CardTitle>Strategy performance by deployment</CardTitle></CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Strategy</TableHead>
                  <TableHead>Symbol</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Today</TableHead>
                  <TableHead className="text-right">Cumulative</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {metrics.map((m) => (
                  <TableRow key={m.strategy_id}>
                    <TableCell className="font-medium">{m.strategy_name}</TableCell>
                    <TableCell className="tabular text-xs">{m.symbol || "—"}</TableCell>
                    <TableCell><Badge variant={m.status === "RUNNING" ? "success" : "muted"}>{m.status}</Badge></TableCell>
                    <TableCell className={cn("text-right tabular", m.today_pnl > 0 ? "text-success" : m.today_pnl < 0 ? "text-destructive" : "")}>{formatINR(m.today_pnl)}</TableCell>
                    <TableCell className={cn("text-right tabular", m.cumulative_pnl > 0 ? "text-success" : m.cumulative_pnl < 0 ? "text-destructive" : "")}>{formatINR(m.cumulative_pnl)}</TableCell>
                  </TableRow>
                ))}
                {metrics.length === 0 && (
                  <TableRow><TableCell colSpan={5} className="py-8 text-center text-muted-foreground">No deployments.</TableCell></TableRow>
                )}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Recent trades</CardTitle></CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Symbol</TableHead>
                  <TableHead className="text-right">Qty</TableHead>
                  <TableHead className="text-right">Net P&L</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {recent.map((t) => (
                  <TableRow key={t.id}>
                    <TableCell className="tabular text-xs">{t.symbol}</TableCell>
                    <TableCell className="text-right tabular">{formatNumber(t.qty, 0)}</TableCell>
                    <TableCell className={cn("text-right tabular", t.pnl > 0 ? "text-success" : t.pnl < 0 ? "text-destructive" : "")}>{formatINR(t.pnl)}</TableCell>
                  </TableRow>
                ))}
                {recent.length === 0 && (
                  <TableRow><TableCell colSpan={3} className="py-8 text-center text-muted-foreground">No trades.</TableCell></TableRow>
                )}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
