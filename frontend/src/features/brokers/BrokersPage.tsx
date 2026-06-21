import { RefreshCw } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useAccountMetrics, useBrokers, useFyersStatus, useSymbolActions } from "@/lib/queries";
import { api } from "@/lib/api";
import { formatINR, cn } from "@/lib/utils";

export default function BrokersPage() {
  const { data: accounts = [] } = useAccountMetrics();
  const { data: brokers = [] } = useBrokers();
  const { data: fyers } = useFyersStatus();
  const { reconnectFyers } = useSymbolActions();

  return (
    <div className="space-y-6">
      <PageHeader
        title="Brokers & Users"
        description="User accounts, broker connections and per-account P&L."
        actions={
          <Button
            variant="outline"
            onClick={() => reconnectFyers.mutate()}
            disabled={reconnectFyers.isPending}
            title={fyers?.available ? "Reconnect the FYERS live feed" : "FYERS login required first"}
          >
            <RefreshCw className={`h-4 w-4 ${reconnectFyers.isPending ? "animate-spin" : ""}`} /> Reconnect FYERS
          </Button>
        }
      />

      <Card>
        <CardContent className="flex flex-wrap items-center gap-3 py-4 text-sm">
          <span className="text-muted-foreground">FYERS session:</span>
          <Badge variant={fyers?.available ? "success" : "muted"}>{fyers?.available ? "Token present" : "Not logged in"}</Badge>
          <span className="text-muted-foreground">Live feed:</span>
          <Badge variant={fyers?.feed?.connected ? "success" : "muted"}>{fyers?.feed?.connected ? "Connected" : "Offline"}</Badge>
          {fyers?.feed?.error && <span className="text-xs text-muted-foreground">({fyers.feed.error})</span>}
          {!fyers?.available && (
            <a className="text-xs text-primary underline" href={`${api.defaults.baseURL}/fyers/login`} target="_blank" rel="noreferrer">
              Login to FYERS →
            </a>
          )}
        </CardContent>
      </Card>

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
