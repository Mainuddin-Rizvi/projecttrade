import { Download } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useTrades } from "@/lib/queries";
import { formatINR, formatNumber, cn } from "@/lib/utils";
import { api } from "@/lib/api";

function fmtTime(iso: string) {
  return new Date(iso).toLocaleString("en-IN", { dateStyle: "short", timeStyle: "short" });
}

export default function TradesPage() {
  const { data: trades = [], isLoading } = useTrades();
  const recent = [...trades].reverse();
  const totalPnl = trades.reduce((s, t) => s + t.pnl, 0);

  const downloadCsv = () => {
    const base = api.defaults.baseURL ?? "/api";
    window.open(`${base}/trades.csv`, "_blank");
  };

  return (
    <div>
      <PageHeader
        title="Trade Log"
        description={`${trades.length} trades · net ${formatINR(totalPnl)}`}
        actions={
          <Button variant="outline" onClick={downloadCsv}>
            <Download className="h-4 w-4" /> Download CSV
          </Button>
        }
      />
      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Entry</TableHead>
                <TableHead>Exit</TableHead>
                <TableHead>Symbol</TableHead>
                <TableHead className="text-right">Qty</TableHead>
                <TableHead className="text-right">Entry ₹</TableHead>
                <TableHead className="text-right">Exit ₹</TableHead>
                <TableHead className="text-right">Charges</TableHead>
                <TableHead className="text-right">Net P&L</TableHead>
                <TableHead>Reason</TableHead>
                <TableHead>Mode</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {recent.slice(0, 500).map((t) => (
                <TableRow key={t.id}>
                  <TableCell className="whitespace-nowrap text-xs">{fmtTime(t.entry_time)}</TableCell>
                  <TableCell className="whitespace-nowrap text-xs">{fmtTime(t.exit_time)}</TableCell>
                  <TableCell className="tabular text-xs">{t.symbol}</TableCell>
                  <TableCell className="text-right tabular">{t.qty}</TableCell>
                  <TableCell className="text-right tabular">{formatNumber(t.entry_price)}</TableCell>
                  <TableCell className="text-right tabular">{formatNumber(t.exit_price)}</TableCell>
                  <TableCell className="text-right tabular text-muted-foreground">{formatNumber(t.charges)}</TableCell>
                  <TableCell className={cn("text-right tabular", t.pnl > 0 ? "text-success" : t.pnl < 0 ? "text-destructive" : "")}>
                    {formatINR(t.pnl)}
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground">{t.exit_reason || "—"}</TableCell>
                  <TableCell>
                    <Badge variant={t.mode === "LIVE" ? "destructive" : "secondary"}>{t.mode}</Badge>
                  </TableCell>
                </TableRow>
              ))}
              {trades.length === 0 && !isLoading && (
                <TableRow>
                  <TableCell colSpan={10} className="py-8 text-center text-muted-foreground">
                    No trades recorded yet.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
      {trades.length > 500 && (
        <p className="mt-3 text-center text-xs text-muted-foreground">
          Showing latest 500 of {trades.length}. Download CSV for the full log.
        </p>
      )}
    </div>
  );
}
