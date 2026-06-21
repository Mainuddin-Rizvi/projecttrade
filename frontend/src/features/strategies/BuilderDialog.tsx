import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useBuilderCatalog } from "@/lib/queries";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onCreate: (body: Record<string, unknown>) => void;
}

interface Condition {
  source: string;
  indicator: string;
  field: string;
  operator: string;
  value: string;
  compare_field: string;
  timeframe: string;
}

const TF = ["1m", "3m", "5m", "15m", "30m", "60m", "D", "W", "M"];

// Module-scope so it keeps a stable identity across renders (avoids remounting).
function Sel({ value, onChange, options }: { value: string; onChange: (v: string) => void; options: string[] }) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger><SelectValue /></SelectTrigger>
      <SelectContent>{options.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}</SelectContent>
    </Select>
  );
}

const blankCondition = (): Condition => ({
  source: "INDICATOR", indicator: "RSI", field: "VALUE", operator: "CROSSES_ABOVE",
  value: "60", compare_field: "", timeframe: "5m",
});

export function BuilderDialog({ open, onOpenChange, onCreate }: Props) {
  const { data: catalog } = useBuilderCatalog();
  const operators = catalog?.operators ?? ["CROSSES_ABOVE", "CROSSES_BELOW", "GREATER_THAN", "LESS_THAN", "EQUALS", "BREAKS_ABOVE", "BREAKS_BELOW"];
  const indicators = catalog?.indicators ?? [];
  const candleFields = catalog?.candle_fields ?? ["OPEN", "HIGH", "LOW", "CLOSE"];
  const slModes = catalog?.stop_loss_modes ?? ["PERCENT", "POINTS"];
  const trailModes = catalog?.trailing_modes ?? ["POINTS", "PERCENT"];

  const [name, setName] = useState("");
  const [symbol, setSymbol] = useState("");
  const [capital, setCapital] = useState(50000);
  const [execTf, setExecTf] = useState("5m");
  const [logic, setLogic] = useState("ALL");
  const [conditions, setConditions] = useState<Condition[]>([blankCondition()]);
  const [sl, setSl] = useState({ mode: "SWING_LOW", value: 1, timeframe: "5m", candle_count: 3 });
  const [trail, setTrail] = useState({ mode: "PREVIOUS_CANDLE_LOW", value: 1, timeframe: "1m", candle_count: 1 });
  const [target, setTarget] = useState({ mode: "PERCENT", value: 20, trailing_enabled: true, trail_mode: "PERCENT", trail_every: 5, lock_by: 2 });
  const [rounding, setRounding] = useState(true);
  const [autoStart, setAutoStart] = useState(false);

  const updateCond = (i: number, patch: Partial<Condition>) =>
    setConditions((cs) => cs.map((c, idx) => (idx === i ? { ...c, ...patch } : c)));

  const submit = () => {
    if (name.trim().length < 3 || symbol.trim().length < 3) return;
    onCreate({
      name: name.trim(),
      symbol: symbol.trim(),
      capital,
      execution_timeframe: execTf,
      condition_logic: logic,
      conditions: conditions.map((c) => ({
        source: c.source,
        indicator: c.source === "INDICATOR" ? c.indicator : "",
        field: c.field,
        operator: c.operator,
        value: c.compare_field ? null : Number(c.value),
        compare_field: c.compare_field || null,
        timeframe: c.timeframe,
        parameters: {},
      })),
      stop_loss: sl,
      trailing_stop: trail,
      target,
      apply_price_rounding: rounding,
      auto_start_paper: autoStart,
    });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-4xl">
        <DialogHeader>
          <DialogTitle>Strategy Builder</DialogTitle>
          <DialogDescription>
            Build a multi-condition strategy with per-condition and per-action timeframes.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-3">
          {/* Basics */}
          <div className="grid grid-cols-1 gap-3 rounded-md border p-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="grid gap-1.5"><Label>Name</Label><Input value={name} onChange={(e) => setName(e.target.value)} placeholder="My strategy" /></div>
            <div className="grid gap-1.5"><Label>Symbol</Label><Input value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder="NSE:NIFTY…" /></div>
            <div className="grid gap-1.5"><Label>Capital (₹)</Label><Input type="number" value={capital} onChange={(e) => setCapital(Number(e.target.value))} /></div>
            <div className="grid gap-1.5"><Label>Exec TF</Label><Sel value={execTf} onChange={setExecTf} options={TF} /></div>
          </div>

          {/* Conditions */}
          <div className="space-y-2 rounded-md border p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase text-muted-foreground">Entry conditions</span>
              <div className="flex items-center gap-2">
                <span className="text-xs text-muted-foreground">Match</span>
                <Sel value={logic} onChange={setLogic} options={["ALL", "ANY"]} />
                <Button size="sm" variant="outline" disabled={conditions.length >= 5} onClick={() => setConditions((c) => [...c, blankCondition()])}>
                  <Plus className="h-3.5 w-3.5" /> Add
                </Button>
              </div>
            </div>
            {conditions.map((c, i) => (
              <div key={i} className="grid grid-cols-2 items-end gap-2 rounded-md bg-muted/40 p-2 sm:grid-cols-3 lg:grid-cols-7">
                <div className="grid gap-1"><Label className="text-[10px]">Source</Label><Sel value={c.source} onChange={(v) => updateCond(i, { source: v })} options={["INDICATOR", "CANDLE"]} /></div>
                <div className="grid gap-1">
                  <Label className="text-[10px]">{c.source === "INDICATOR" ? "Indicator" : "Field"}</Label>
                  {c.source === "INDICATOR"
                    ? <Sel value={c.indicator} onChange={(v) => updateCond(i, { indicator: v })} options={indicators.map((x) => x.id)} />
                    : <Sel value={c.field} onChange={(v) => updateCond(i, { field: v })} options={candleFields} />}
                </div>
                <div className="grid gap-1"><Label className="text-[10px]">Field</Label><Input value={c.field} onChange={(e) => updateCond(i, { field: e.target.value })} /></div>
                <div className="grid gap-1"><Label className="text-[10px]">Operator</Label><Sel value={c.operator} onChange={(v) => updateCond(i, { operator: v })} options={operators} /></div>
                <div className="grid gap-1"><Label className="text-[10px]">Value</Label><Input value={c.value} onChange={(e) => updateCond(i, { value: e.target.value, compare_field: "" })} placeholder="num" /></div>
                <div className="grid gap-1"><Label className="text-[10px]">TF</Label><Sel value={c.timeframe} onChange={(v) => updateCond(i, { timeframe: v })} options={TF} /></div>
                <Button size="icon" variant="ghost" disabled={conditions.length <= 1} onClick={() => setConditions((cs) => cs.filter((_, idx) => idx !== i))}>
                  <Trash2 className="h-4 w-4 text-destructive" />
                </Button>
              </div>
            ))}
          </div>

          {/* Stop / trailing / target */}
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-2 rounded-md border p-3">
              <span className="text-xs font-semibold uppercase text-muted-foreground">Stop loss</span>
              <div className="grid gap-1"><Label className="text-[10px]">Mode</Label><Sel value={sl.mode} onChange={(v) => setSl({ ...sl, mode: v })} options={slModes} /></div>
              <div className="grid gap-1"><Label className="text-[10px]">Value</Label><Input type="number" value={sl.value} onChange={(e) => setSl({ ...sl, value: Number(e.target.value) })} /></div>
              <div className="grid gap-1"><Label className="text-[10px]">Timeframe</Label><Sel value={sl.timeframe} onChange={(v) => setSl({ ...sl, timeframe: v })} options={TF} /></div>
              <div className="grid gap-1"><Label className="text-[10px]">Candle count</Label><Input type="number" value={sl.candle_count} onChange={(e) => setSl({ ...sl, candle_count: Number(e.target.value) })} /></div>
            </div>
            <div className="space-y-2 rounded-md border p-3">
              <span className="text-xs font-semibold uppercase text-muted-foreground">Trailing stop</span>
              <div className="grid gap-1"><Label className="text-[10px]">Mode</Label><Sel value={trail.mode} onChange={(v) => setTrail({ ...trail, mode: v })} options={trailModes} /></div>
              <div className="grid gap-1"><Label className="text-[10px]">Value</Label><Input type="number" value={trail.value} onChange={(e) => setTrail({ ...trail, value: Number(e.target.value) })} /></div>
              <div className="grid gap-1"><Label className="text-[10px]">Timeframe</Label><Sel value={trail.timeframe} onChange={(v) => setTrail({ ...trail, timeframe: v })} options={TF} /></div>
              <div className="grid gap-1"><Label className="text-[10px]">Candle count</Label><Input type="number" value={trail.candle_count} onChange={(e) => setTrail({ ...trail, candle_count: Number(e.target.value) })} /></div>
            </div>
            <div className="space-y-2 rounded-md border p-3">
              <span className="text-xs font-semibold uppercase text-muted-foreground">Target</span>
              <div className="grid gap-1"><Label className="text-[10px]">Mode</Label><Sel value={target.mode} onChange={(v) => setTarget({ ...target, mode: v })} options={["PERCENT", "POINTS"]} /></div>
              <div className="grid gap-1"><Label className="text-[10px]">Value</Label><Input type="number" value={target.value} onChange={(e) => setTarget({ ...target, value: Number(e.target.value) })} /></div>
              <div className="flex items-center justify-between"><Label className="text-[10px]">Trail after target</Label><Switch checked={target.trailing_enabled} onCheckedChange={(v) => setTarget({ ...target, trailing_enabled: v })} /></div>
              <div className="grid grid-cols-2 gap-1">
                <div className="grid gap-1"><Label className="text-[10px]">Trail every</Label><Input type="number" value={target.trail_every} onChange={(e) => setTarget({ ...target, trail_every: Number(e.target.value) })} /></div>
                <div className="grid gap-1"><Label className="text-[10px]">Lock by</Label><Input type="number" value={target.lock_by} onChange={(e) => setTarget({ ...target, lock_by: Number(e.target.value) })} /></div>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-6 rounded-md border p-3">
            <div className="flex items-center gap-2"><Switch checked={rounding} onCheckedChange={setRounding} /><Label>Apply price rounding</Label></div>
            <div className="flex items-center gap-2"><Switch checked={autoStart} onCheckedChange={setAutoStart} /><Label>Auto-start (paper)</Label></div>
          </div>
        </div>

        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button onClick={submit} disabled={name.trim().length < 3 || symbol.trim().length < 3}>Create strategy</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
