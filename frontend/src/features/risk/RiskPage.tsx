import { useEffect, useState } from "react";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import { useRisk, useRiskActions } from "@/lib/queries";

export default function RiskPage() {
  const { data: risk } = useRisk();
  const { setKillSwitch, updateLimits } = useRiskActions();
  const [form, setForm] = useState({
    master_live_enabled: false,
    max_daily_loss: 5000,
    max_trades_per_day: 50,
    max_order_qty: 1000,
  });

  useEffect(() => {
    if (risk)
      setForm({
        master_live_enabled: risk.master_live_enabled,
        max_daily_loss: risk.max_daily_loss,
        max_trades_per_day: risk.max_trades_per_day,
        max_order_qty: risk.max_order_qty,
      });
  }, [risk]);

  return (
    <div className="space-y-6">
      <PageHeader title="Risk" description="Master controls that gate all order execution." />

      <Card className={risk?.kill_switch ? "border-destructive" : ""}>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            {risk?.kill_switch ? (
              <ShieldAlert className="h-5 w-5 text-destructive" />
            ) : (
              <ShieldCheck className="h-5 w-5 text-success" />
            )}
            Master Kill Switch
          </CardTitle>
        </CardHeader>
        <CardContent className="flex items-center justify-between">
          <div className="text-sm text-muted-foreground">
            When ON, all order placement is blocked immediately (paper and live).
            <div className="mt-1">
              Status:{" "}
              <Badge variant={risk?.kill_switch ? "destructive" : "success"}>
                {risk?.kill_switch ? "ENGAGED" : "Clear"}
              </Badge>
            </div>
          </div>
          <Switch
            checked={!!risk?.kill_switch}
            onCheckedChange={(v) => setKillSwitch.mutate(v)}
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Risk Limits</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center justify-between rounded-md border p-3">
            <div>
              <Label>Master Live Trading</Label>
              <p className="text-xs text-muted-foreground">Live orders are also gated by broker credentials.</p>
            </div>
            <Switch
              checked={form.master_live_enabled}
              onCheckedChange={(v) => setForm((f) => ({ ...f, master_live_enabled: v }))}
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="grid gap-1.5">
              <Label>Max daily loss (₹)</Label>
              <Input
                type="number"
                value={form.max_daily_loss}
                onChange={(e) => setForm((f) => ({ ...f, max_daily_loss: Number(e.target.value) }))}
              />
            </div>
            <div className="grid gap-1.5">
              <Label>Max trades / day</Label>
              <Input
                type="number"
                value={form.max_trades_per_day}
                onChange={(e) => setForm((f) => ({ ...f, max_trades_per_day: Number(e.target.value) }))}
              />
            </div>
            <div className="grid gap-1.5">
              <Label>Max order qty</Label>
              <Input
                type="number"
                value={form.max_order_qty}
                onChange={(e) => setForm((f) => ({ ...f, max_order_qty: Number(e.target.value) }))}
              />
            </div>
          </div>
          <div className="flex justify-end">
            <Button onClick={() => updateLimits.mutate(form)}>Save limits</Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
