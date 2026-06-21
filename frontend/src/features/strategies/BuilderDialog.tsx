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
  timeframe: string;
}

const TF = ["1m", "3m", "5m", "15m", "30m", "60m", "D", "W", "M"];
const CANDLE_FIELDS = ["OPEN", "HIGH", "LOW", "CLOSE"];

const blankCondition = (): Condition => ({
  source: "INDICATOR", indicator: "RSI", field: "VALUE", operator: "CROSSES_ABOVE",
  value: "60", timeframe: "5m",
});

// Module scope -> stable identity across renders (no remount / focus loss).
function Sel({ value, onChange, options, label }: { value: string; onChange: (v: string) => void; options: string[]; label: string }) {
  return (
    <div className="grid gap-1">
      <Label className="text-[10px]">{label}</Label>
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger><SelectValue /></SelectTrigger>
        <SelectContent>{options.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}</SelectContent>
      </Select>
    </div>
  );
}

function NumBox({ value, onChange, label }: { value: number; onChange: (n: number) => void; label: string }) {
  return (
    <div className="grid gap-1">
      <Label className="text-[10px]">{label}</Label>
      <Input type="number" value={value} onChange={(e) => onChange(Number(e.target.value))} />
    </div>
  );
}

export function BuilderDialog({ open, onOpenChange, onCreate }: Props) {
  const { data: catalog } = useBuilderCatalog();
  const operators = catalog?.operators ?? ["CROSSES_ABOVE", "CROSSES_BELOW", "GREATER_THAN", "LESS_THAN", "EQUALS", "BREAKS_ABOVE", "BREAKS_BELOW"];
  const indicators = catalog?.indicators ?? [];
  const indicatorIds = indicators.length ? indicators.map((x) => x.id) : ["RSI", "SMA", "EMA", "MACD"];
  const slModes = catalog?.stop_loss_modes ?? ["PERCENT", "POINTS"];
  const trailModes = catalog?.trailing_modes ?? ["POINTS", "PERCENT"];
  const fieldsFor = (indId: string) => indicators.find((x) => x.id === indId)?.fields ?? ["VALUE"];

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

  const setSource = (i: number, source: string) =>
    updateCond(i, source === "CANDLE"
      ? { source, field: "CLOSE" }
      : { source, field: fieldsFor(conditions[i].indicator)[0] });

  const setIndicator = (i: number, indicator: string) =>
    updateCond(i, { indicator, field: fieldsFor(indicator)[0] });

  const submit = () => {
    if (name.trim().length < 3 || symbol.trim().length < 3) return;
    onCreate({
      name: name.trim(), symbol: symbol.trim(), capital, execution_timeframe: execTf,
      condition_logic: logic,
      conditions: conditions.map((c) => ({
        source: c.source, indicator: c.source === "INDICATOR" ? c.indicator : "",
        field: c.field, operator: c.operator, value: Number(c.value),
        compare_field: null, timeframe: c.timeframe, parameters: {},
      })),
      stop_loss: sl, trailing_stop: trail, target,
      apply_price_rounding: rounding, auto_start_paper: autoStart,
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
            <Sel label="Execution timeframe" value={execTf} onChange={setExecTf} options={TF} />
          </div>

          {/* Conditions */}
          <div className="space-y-2 rounded-md border p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold uppercase text-muted-foreground">Entry conditions</span>
              <div className="flex items-center gap-2">
                <span className="text-xs text-muted-foreground">Match</span>
                <div className="w-24"><Sel label="" value={logic} onChange={setLogic} options={["ALL", "ANY"]} /></div>
                <Button size="sm" variant="outline" disabled={conditions.length >= 5} onClick={() => setConditions((c) => [...c, blankCondition()])}>
                  <Plus className="h-3.5 w-3.5" /> Add
                </Button>
              </div>
            </div>

            {conditions.map((c, i) => (
              <div key={i} className="rounded-md border bg-muted/30 p-2.5">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-[11px] font-medium text-muted-foreground">Condition {i + 1}</span>
                  <Button size="icon" variant="ghost" className="h-6 w-6" disabled={conditions.length <= 1}
                    onClick={() => setConditions((cs) => cs.filter((_, idx) => idx !== i))}>
                    <Trash2 className="h-3.5 w-3.5 text-destructive" />
                  </Button>
                </div>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                  <Sel label="Source" value={c.source} onChange={(v) => setSource(i, v)} options={["INDICATOR", "CANDLE"]} />
                  {c.source === "INDICATOR" ? (
                    <>
                      <Sel label="Indicator" value={c.indicator} onChange={(v) => setIndicator(i, v)} options={indicatorIds} />
                      <Sel label="Field" value={c.field} onChange={(v) => updateCond(i, { field: v })} options={fieldsFor(c.indicator)} />
                    </>
                  ) : (
                    <Sel label="Candle field" value={c.field} onChange={(v) => updateCond(i, { field: v })} options={CANDLE_FIELDS} />
                  )}
                  <Sel label="Operator" value={c.operator} onChange={(v) => updateCond(i, { operator: v })} options={operators} />
                  <NumBox label="Value" value={Number(c.value)} onChange={(n) => updateCond(i, { value: String(n) })} />
                  <Sel label="Timeframe" value={c.timeframe} onChange={(v) => updateCond(i, { timeframe: v })} options={TF} />
                </div>
              </div>
            ))}
          </div>

          {/* Stop / trailing / target */}
          <div className="grid gap-3 lg:grid-cols-3">
            <div className="space-y-2 rounded-md border p-3">
              <span className="text-xs font-semibold uppercase text-muted-foreground">Stop loss</span>
              <Sel label="Mode" value={sl.mode} onChange={(v) => setSl({ ...sl, mode: v })} options={slModes} />
              <div className="grid grid-cols-2 gap-2">
                <NumBox label="Value" value={sl.value} onChange={(n) => setSl({ ...sl, value: n })} />
                <NumBox label="Candle count" value={sl.candle_count} onChange={(n) => setSl({ ...sl, candle_count: n })} />
              </div>
              <Sel label="Timeframe" value={sl.timeframe} onChange={(v) => setSl({ ...sl, timeframe: v })} options={TF} />
            </div>
            <div className="space-y-2 rounded-md border p-3">
              <span className="text-xs font-semibold uppercase text-muted-foreground">Trailing stop</span>
              <Sel label="Mode" value={trail.mode} onChange={(v) => setTrail({ ...trail, mode: v })} options={trailModes} />
              <div className="grid grid-cols-2 gap-2">
                <NumBox label="Value" value={trail.value} onChange={(n) => setTrail({ ...trail, value: n })} />
                <NumBox label="Candle count" value={trail.candle_count} onChange={(n) => setTrail({ ...trail, candle_count: n })} />
              </div>
              <Sel label="Timeframe" value={trail.timeframe} onChange={(v) => setTrail({ ...trail, timeframe: v })} options={TF} />
            </div>
            <div className="space-y-2 rounded-md border p-3">
              <span className="text-xs font-semibold uppercase text-muted-foreground">Target</span>
              <Sel label="Mode" value={target.mode} onChange={(v) => setTarget({ ...target, mode: v })} options={["PERCENT", "POINTS"]} />
              <div className="grid grid-cols-2 gap-2">
                <NumBox label="Value" value={target.value} onChange={(n) => setTarget({ ...target, value: n })} />
                <div className="grid gap-1">
                  <Label className="text-[10px]">Trail after target</Label>
                  <div className="flex h-9 items-center"><Switch checked={target.trailing_enabled} onCheckedChange={(v) => setTarget({ ...target, trailing_enabled: v })} /></div>
                </div>
                <NumBox label="Trail every" value={target.trail_every} onChange={(n) => setTarget({ ...target, trail_every: n })} />
                <NumBox label="Lock by" value={target.lock_by} onChange={(n) => setTarget({ ...target, lock_by: n })} />
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-6 rounded-md border p-3">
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
