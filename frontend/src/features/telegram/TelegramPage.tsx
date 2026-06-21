import { useEffect, useState } from "react";
import { Download, Send, Trash2 } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useTelegramStatus, useTelegramHistory, useTelegramActions } from "@/lib/queries";
import { api } from "@/lib/api";

const ACTION_VARIANT: Record<string, "success" | "muted" | "destructive" | "secondary"> = {
  ENTRY: "success", SETUP: "secondary", EXIT: "destructive", PARTIAL_EXIT: "secondary",
  UPDATE_SL: "secondary", UPDATE_TARGETS: "secondary", UNRECOGNIZED: "muted",
};

export default function TelegramPage() {
  const { data: status } = useTelegramStatus();
  const { data: logs = [] } = useTelegramHistory();
  const { updateConfig, testCommand, clearLogs } = useTelegramActions();

  const [cfg, setCfg] = useState({
    enabled: false, channel_username: "smatradingsl11", strategy_id: "",
    capital: 50000, auto_execute: false, exit_on_first_target: true,
  });
  const [test, setTest] = useState("");
  const [parsed, setParsed] = useState<string | null>(null);

  useEffect(() => {
    if (status)
      setCfg({
        enabled: status.enabled, channel_username: status.channel_username,
        strategy_id: status.strategy_id, capital: status.capital,
        auto_execute: status.auto_execute, exit_on_first_target: status.exit_on_first_target,
      });
  }, [status]);

  const runTest = () => {
    if (!test.trim()) return;
    testCommand.mutate(test, {
      onSuccess: (res) => setParsed(JSON.stringify((res.data as { parsed: unknown }).parsed, null, 2)),
    });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Telegram Trade Bridge"
        description="Parse channel commands into paper actions. Paper-only by default; market-session guarded."
        actions={
          <div className="flex gap-2">
            <Badge variant={status?.bot_token_configured ? "success" : "muted"}>
              Bot {status?.bot_token_configured ? "configured" : "not set"}
            </Badge>
            <Badge variant={status?.market_open ? "success" : "muted"}>
              {status?.market_open ? "Market open" : "Market closed"}
            </Badge>
          </div>
        }
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Setup</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-1.5">
              <Label>Channel username</Label>
              <Input value={cfg.channel_username} onChange={(e) => setCfg((c) => ({ ...c, channel_username: e.target.value }))} />
            </div>
            <div className="grid gap-1.5">
              <Label>Capital (₹)</Label>
              <Input type="number" value={cfg.capital} onChange={(e) => setCfg((c) => ({ ...c, capital: Number(e.target.value) }))} />
            </div>
            {([
              ["enabled", "Monitor channel"],
              ["auto_execute", "Auto execute (paper)"],
              ["exit_on_first_target", "Exit full qty at first target"],
            ] as const).map(([k, label]) => (
              <div key={k} className="flex items-center justify-between rounded-md border p-3">
                <Label>{label}</Label>
                <Switch checked={cfg[k] as boolean} onCheckedChange={(v) => setCfg((c) => ({ ...c, [k]: v }))} />
              </div>
            ))}
            <div className="flex justify-end">
              <Button onClick={() => updateConfig.mutate(cfg)}>Save Telegram setup</Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Test a command</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <div className="flex gap-2">
              <Input
                placeholder="PE 23200 near 81 SL 78 · Buy CE 23500 at CMP SL 48 Target 55/56"
                value={test}
                onChange={(e) => setTest(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && runTest()}
              />
              <Button onClick={runTest} disabled={testCommand.isPending}><Send className="h-4 w-4" /> Test</Button>
            </div>
            {parsed && (
              <pre className="max-h-48 overflow-auto rounded-md bg-muted p-3 text-xs">{parsed}</pre>
            )}
            <p className="text-xs text-muted-foreground">
              Parses and logs the command without sending or executing. Free-form chatter is ignored.
            </p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Command Log ({status?.log_count ?? logs.length})</CardTitle>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={() => window.open(`${api.defaults.baseURL}/telegram/logs.csv`, "_blank")}>
              <Download className="h-4 w-4" /> CSV
            </Button>
            <Button variant="ghost" size="sm" onClick={() => clearLogs.mutate()}>
              <Trash2 className="h-4 w-4 text-destructive" /> Clear
            </Button>
          </div>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Time</TableHead>
                <TableHead>Message</TableHead>
                <TableHead>Action</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Detail</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {logs.map((l) => (
                <TableRow key={l.id}>
                  <TableCell className="whitespace-nowrap text-xs">{new Date(l.time).toLocaleString("en-IN", { dateStyle: "short", timeStyle: "short" })}</TableCell>
                  <TableCell className="max-w-xs truncate text-xs">{l.text}</TableCell>
                  <TableCell><Badge variant={ACTION_VARIANT[l.action] ?? "secondary"}>{l.action}</Badge></TableCell>
                  <TableCell className="text-xs">{l.status}</TableCell>
                  <TableCell className="max-w-xs truncate text-xs text-muted-foreground">{l.detail}</TableCell>
                </TableRow>
              ))}
              {logs.length === 0 && (
                <TableRow><TableCell colSpan={5} className="py-8 text-center text-muted-foreground">No Telegram commands yet.</TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
