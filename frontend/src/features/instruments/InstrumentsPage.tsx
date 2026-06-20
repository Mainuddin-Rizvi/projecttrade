import { useMemo } from "react";
import { Play, Square } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useStrategies, useStrategyActions } from "@/lib/queries";

export default function InstrumentsPage() {
  const { data: strategies = [] } = useStrategies();
  const actions = useStrategyActions();
  const deployments = useMemo(() => strategies.filter((s) => !s.is_template && s.symbol), [strategies]);

  return (
    <div>
      <PageHeader
        title="Instruments"
        description="Instruments with an assigned strategy. Toggle each ON/OFF for paper/live."
      />
      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Symbol</TableHead>
                <TableHead>Instrument</TableHead>
                <TableHead>Expiry</TableHead>
                <TableHead>Strike / Type</TableHead>
                <TableHead>Strategy</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">ON / OFF</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {deployments.map((s) => {
                const running = s.status === "RUNNING";
                const c = s.config as Record<string, unknown>;
                return (
                  <TableRow key={s.id}>
                    <TableCell className="tabular text-xs">{s.symbol}</TableCell>
                    <TableCell className="text-xs">{(c.instrument_name as string) || "—"}</TableCell>
                    <TableCell className="text-xs">{(c.instrument_expiry as string) || "—"}</TableCell>
                    <TableCell className="text-xs">
                      {c.instrument_strike ? `${c.instrument_strike} ${(c.instrument_option_type as string) || ""}` : "—"}
                    </TableCell>
                    <TableCell className="text-xs">{s.name}</TableCell>
                    <TableCell>
                      <Badge variant={running ? "success" : "muted"}>{s.status}</Badge>
                    </TableCell>
                    <TableCell className="text-right">
                      {running ? (
                        <Button size="sm" variant="ghost" onClick={() => actions.stop.mutate(s.id)}>
                          <Square className="h-4 w-4 text-destructive" /> OFF
                        </Button>
                      ) : (
                        <Button size="sm" variant="ghost" onClick={() => actions.start.mutate(s.id)}>
                          <Play className="h-4 w-4 text-success" /> ON
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                );
              })}
              {deployments.length === 0 && (
                <TableRow>
                  <TableCell colSpan={7} className="py-8 text-center text-muted-foreground">
                    No instruments assigned. Deploy a template from the Strategies page.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
