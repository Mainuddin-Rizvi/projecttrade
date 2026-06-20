import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useAccountMetrics, useBrokers } from "@/lib/queries";
import { formatINR, cn } from "@/lib/utils";

export default function BrokersPage() {
  const { data: accounts = [] } = useAccountMetrics();
  const { data: brokers = [] } = useBrokers();

  return (
    <div className="space-y-6">
      <PageHeader title="Brokers & Users" description="User accounts, broker connections and per-account P&L." />

      <Card>
        <CardHeader>
          <CardTitle>Accounts</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>User</TableHead>
                <TableHead>Broker</TableHead>
                <TableHead>Strategies</TableHead>
                <TableHead>Connected</TableHead>
                <TableHead className="text-right">Today P&L</TableHead>
                <TableHead className="text-right">Overall P&L</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {accounts.map((a) => (
                <TableRow key={a.account_id}>
                  <TableCell>
                    <div className="font-medium">{a.username}</div>
                    <div className="text-xs text-muted-foreground">{a.email || a.mobile || a.account_id}</div>
                  </TableCell>
                  <TableCell><Badge variant="secondary">{a.broker}</Badge></TableCell>
                  <TableCell className="max-w-xs truncate text-xs text-muted-foreground">{a.strategies}</TableCell>
                  <TableCell>
                    <Badge variant={a.connected ? "success" : "muted"}>{a.connected ? "Yes" : "No"}</Badge>
                  </TableCell>
                  <TableCell className={cn("text-right tabular", a.today_pnl > 0 ? "text-success" : a.today_pnl < 0 ? "text-destructive" : "")}>
                    {formatINR(a.today_pnl)}
                  </TableCell>
                  <TableCell className={cn("text-right tabular", a.overall_pnl > 0 ? "text-success" : a.overall_pnl < 0 ? "text-destructive" : "")}>
                    {formatINR(a.overall_pnl)}
                  </TableCell>
                </TableRow>
              ))}
              {accounts.length === 0 && (
                <TableRow>
                  <TableCell colSpan={6} className="py-8 text-center text-muted-foreground">No accounts.</TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Broker Connections</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {brokers.map((b) => (
            <div key={b.id} className="flex items-center justify-between rounded-md border p-3">
              <div>
                <div className="font-medium">{b.display_name}</div>
                <div className="text-xs uppercase text-muted-foreground">{b.broker}</div>
              </div>
              <div className="flex flex-col items-end gap-1">
                <Badge variant={b.connected ? "success" : "muted"}>{b.connected ? "Connected" : "Offline"}</Badge>
                {b.live_enabled && <Badge variant="destructive">Live</Badge>}
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
