import { useEffect, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import { useScheduler, useSchedulerActions } from "@/lib/queries";

export default function SchedulerPage() {
  const { data: sched } = useScheduler();
  const { update } = useSchedulerActions();
  const [form, setForm] = useState({
    enabled: false,
    start_time: "09:15",
    stop_time: "15:30",
    weekdays_only: true,
    auto_start_paper: true,
    auto_stop_paper: true,
  });

  useEffect(() => {
    if (sched)
      setForm({
        enabled: sched.enabled,
        start_time: sched.start_time,
        stop_time: sched.stop_time,
        weekdays_only: sched.weekdays_only,
        auto_start_paper: sched.auto_start_paper,
        auto_stop_paper: sched.auto_stop_paper,
      });
  }, [sched]);

  const toggle = (k: keyof typeof form) => (v: boolean) => setForm((f) => ({ ...f, [k]: v }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Scheduler"
        description="Automatically start and stop paper trading around the market session (IST)."
        actions={
          <Badge variant={sched?.market_open_now ? "success" : "muted"}>
            {sched?.market_open_now ? "Market open" : "Market closed"}
          </Badge>
        }
      />
      <Card>
        <CardHeader>
          <CardTitle>Market Session</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center justify-between rounded-md border p-3">
            <Label>Scheduler enabled</Label>
            <Switch checked={form.enabled} onCheckedChange={toggle("enabled")} />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="grid gap-1.5">
              <Label>Start time (IST)</Label>
              <Input type="time" value={form.start_time} onChange={(e) => setForm((f) => ({ ...f, start_time: e.target.value }))} />
            </div>
            <div className="grid gap-1.5">
              <Label>Stop time (IST)</Label>
              <Input type="time" value={form.stop_time} onChange={(e) => setForm((f) => ({ ...f, stop_time: e.target.value }))} />
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            {([
              ["weekdays_only", "Weekdays only"],
              ["auto_start_paper", "Auto start paper"],
              ["auto_stop_paper", "Auto stop paper"],
            ] as const).map(([k, label]) => (
              <div key={k} className="flex items-center justify-between rounded-md border p-3">
                <Label>{label}</Label>
                <Switch checked={form[k]} onCheckedChange={toggle(k)} />
              </div>
            ))}
          </div>
          <div className="flex items-center justify-between">
            <p className="text-xs text-muted-foreground">
              Server time (IST): {sched?.server_time_ist ?? "—"}
            </p>
            <Button onClick={() => update.mutate(form)}>Save scheduler</Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
