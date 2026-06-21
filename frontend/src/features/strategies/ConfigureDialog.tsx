import { useState } from "react";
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
import type { Strategy } from "@/lib/types";

interface Props {
  strategy: Strategy;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSave: (body: Record<string, unknown>) => void;
}

const cfgNum = (s: Strategy, key: string, fallback: number) =>
  typeof s.config[key] === "number" ? (s.config[key] as number) : fallback;
const cfgStr = (s: Strategy, key: string, fallback: string) =>
  typeof s.config[key] === "string" ? (s.config[key] as string) : fallback;
const cfgBool = (s: Strategy, key: string, fallback: boolean) =>
  typeof s.config[key] === "boolean" ? (s.config[key] as boolean) : fallback;

const TF = ["1m", "3m", "5m", "15m", "30m", "60m", "D", "W", "M"];

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="space-y-3 rounded-md border p-3">
      <div className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{title}</div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">{children}</div>
    </div>
  );
}

export function ConfigureDialog({ strategy, open, onOpenChange, onSave }: Props) {
  const { data: catalog } = useBuilderCatalog();
  const slModes = catalog?.stop_loss_modes ?? ["PERCENT", "POINTS", "SWING_LOW", "SWING_HIGH_CANDLE_LOW", "PREVIOUS_N_CANDLE_LOW"];
  const trailModes = catalog?.trailing_modes ?? ["POINTS", "PERCENT", "EVERY_CANDLE_LOW", "PREVIOUS_CANDLE_LOW", "SWING_LOW", "SWING_HIGH_CANDLE_LOW", "PREVIOUS_N_CANDLE_LOW"];

  const [form, setForm] = useState({
    timeframe: strategy.timeframe || "1m",
    capital: strategy.capital,
    fractal_bars: cfgNum(strategy, "fractal_bars", 2),
    apply_price_rounding: cfgBool(strategy, "apply_price_rounding", false),
    // per-action timeframes
    entry_timeframe: cfgStr(strategy, "entry_timeframe", strategy.timeframe || "1m"),
    sl_timeframe: cfgStr(strategy, "sl_timeframe", strategy.timeframe || "1m"),
    trailing_timeframe: cfgStr(strategy, "trailing_timeframe", strategy.timeframe || "1m"),
    target_timeframe: cfgStr(strategy, "target_timeframe", strategy.timeframe || "1m"),
    reentry_timeframe: cfgStr(strategy, "reentry_timeframe", "1m"),
    // initial SL
    initial_sl_mode: cfgStr(strategy, "initial_sl_mode", "PERCENT"),
    initial_sl_value: cfgNum(strategy, "initial_sl_value", 1),
    initial_sl_candle_count: cfgNum(strategy, "initial_sl_candle_count", 1),
    // trailing
    trailing_sl_mode: cfgStr(strategy, "trailing_sl_mode", "POINTS"),
    trailing_sl_every: cfgNum(strategy, "trailing_sl_every", 1),
    trailing_sl_by: cfgNum(strategy, "trailing_sl_by", 1),
    trailing_sl_candle_count: cfgNum(strategy, "trailing_sl_candle_count", 1),
    // target
    target_mode: cfgStr(strategy, "target_mode", "PERCENT"),
    target_value: cfgNum(strategy, "target_value", 15),
    target_trailing_enabled: cfgBool(strategy, "target_trailing_enabled", true),
    // profit lock
    profit_trail_mode: cfgStr(strategy, "profit_trail_mode", "PERCENT"),
    profit_trail_every: cfgNum(strategy, "profit_trail_every", 5),
    profit_lock_mode: cfgStr(strategy, "profit_lock_mode", "POINTS"),
    profit_lock_by: cfgNum(strategy, "profit_lock_by", 1),
    // re-entry
    reentry_enabled: cfgBool(strategy, "reentry_enabled", true),
    max_reentries: cfgNum(strategy, "max_reentries", 10),
    // paper costs
    paper_brokerage_per_order: cfgNum(strategy, "paper_brokerage_per_order", 20),
    paper_other_charges_pct: cfgNum(strategy, "paper_other_charges_pct", 0.05),
    paper_slippage_bps: cfgNum(strategy, "paper_slippage_bps", 0),
  });

  const set = (k: string, v: string | number | boolean) => setForm((f) => ({ ...f, [k]: v }));
  const num = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => set(k, Number(e.target.value));

  const Field = ({ label, k, step = "0.01" }: { label: string; k: keyof typeof form; step?: string }) => (
    <div className="grid gap-1.5">
      <Label>{label}</Label>
      <Input type="number" step={step} value={form[k] as number} onChange={num(k)} />
    </div>
  );
  const ModeSel = ({ label, k, options }: { label: string; k: keyof typeof form; options: string[] }) => (
    <div className="grid gap-1.5">
      <Label>{label}</Label>
      <Select value={form[k] as string} onValueChange={(v) => set(k, v)}>
        <SelectTrigger><SelectValue /></SelectTrigger>
        <SelectContent>{options.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}</SelectContent>
      </Select>
    </div>
  );
  const TFSel = ({ label, k }: { label: string; k: keyof typeof form }) => <ModeSel label={label} k={k} options={TF} />;
  const Toggle = ({ label, k }: { label: string; k: keyof typeof form }) => (
    <div className="flex items-center justify-between rounded-md border px-3 py-2">
      <Label>{label}</Label>
      <Switch checked={form[k] as boolean} onCheckedChange={(v) => set(k, v)} />
    </div>
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-3xl">
        <DialogHeader>
          <DialogTitle>Configure “{strategy.name}”</DialogTitle>
          <DialogDescription>
            Full rule set with per-action timeframes. Stop the strategy before changing.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-3">
          <Section title="Execution">
            <TFSel label="Execution timeframe" k="timeframe" />
            <Field label="Capital (₹)" k="capital" step="1" />
            <Field label="Fractal bars (WF)" k="fractal_bars" step="1" />
          </Section>

          <Section title="Per-action timeframes">
            <TFSel label="Entry" k="entry_timeframe" />
            <TFSel label="Stop loss" k="sl_timeframe" />
            <TFSel label="Trailing" k="trailing_timeframe" />
            <TFSel label="Target" k="target_timeframe" />
            <TFSel label="Re-entry reset" k="reentry_timeframe" />
          </Section>

          <Section title="Initial stop loss">
            <ModeSel label="Mode" k="initial_sl_mode" options={slModes} />
            <Field label="Value" k="initial_sl_value" />
            <Field label="Candle count (N)" k="initial_sl_candle_count" step="1" />
          </Section>

          <Section title="Trailing stop">
            <ModeSel label="Mode" k="trailing_sl_mode" options={trailModes} />
            <Field label="Every" k="trailing_sl_every" />
            <Field label="Move by" k="trailing_sl_by" />
            <Field label="Candle count (N)" k="trailing_sl_candle_count" step="1" />
          </Section>

          <Section title="Target & profit lock">
            <ModeSel label="Target mode" k="target_mode" options={["PERCENT", "POINTS"]} />
            <Field label="Target value" k="target_value" />
            <Toggle label="Trail after target" k="target_trailing_enabled" />
            <ModeSel label="Profit-trail mode" k="profit_trail_mode" options={["PERCENT", "POINTS"]} />
            <Field label="Trail every (above target)" k="profit_trail_every" />
            <ModeSel label="Lock mode" k="profit_lock_mode" options={["POINTS", "PERCENT"]} />
            <Field label="Lock by" k="profit_lock_by" />
          </Section>

          <Section title="Re-entry & rounding">
            <Toggle label="Allow re-entry" k="reentry_enabled" />
            <Field label="Max re-entries" k="max_reentries" step="1" />
            <Toggle label="Apply price rounding" k="apply_price_rounding" />
          </Section>

          <Section title="Paper costs">
            <Field label="Brokerage / order (₹)" k="paper_brokerage_per_order" />
            <Field label="Other charges %" k="paper_other_charges_pct" />
            <Field label="Slippage (bps)" k="paper_slippage_bps" />
          </Section>
        </div>

        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button onClick={() => onSave(form)}>Save configuration</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
