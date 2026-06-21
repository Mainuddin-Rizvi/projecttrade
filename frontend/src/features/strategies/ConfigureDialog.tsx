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

// Field components are defined at module scope (NOT inside the dialog) so they keep a
// stable identity across renders — otherwise number inputs would lose focus after
// every keystroke.
function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="space-y-3 rounded-md border p-3">
      <div className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{title}</div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">{children}</div>
    </div>
  );
}

function NumField({ label, value, step = "0.01", onChange }: { label: string; value: number; step?: string; onChange: (n: number) => void }) {
  return (
    <div className="grid gap-1.5">
      <Label>{label}</Label>
      <Input type="number" step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} />
    </div>
  );
}

function SelField({ label, value, options, onChange }: { label: string; value: string; options: string[]; onChange: (v: string) => void }) {
  return (
    <div className="grid gap-1.5">
      <Label>{label}</Label>
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger><SelectValue /></SelectTrigger>
        <SelectContent>{options.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}</SelectContent>
      </Select>
    </div>
  );
}

function ToggleField({ label, value, onChange }: { label: string; value: boolean; onChange: (v: boolean) => void }) {
  return (
    <div className="flex items-center justify-between gap-2 rounded-md border px-3 py-2">
      <Label className="leading-tight">{label}</Label>
      <Switch checked={value} onCheckedChange={onChange} />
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
    entry_timeframe: cfgStr(strategy, "entry_timeframe", strategy.timeframe || "1m"),
    sl_timeframe: cfgStr(strategy, "sl_timeframe", strategy.timeframe || "1m"),
    trailing_timeframe: cfgStr(strategy, "trailing_timeframe", strategy.timeframe || "1m"),
    target_timeframe: cfgStr(strategy, "target_timeframe", strategy.timeframe || "1m"),
    reentry_timeframe: cfgStr(strategy, "reentry_timeframe", "1m"),
    initial_sl_mode: cfgStr(strategy, "initial_sl_mode", "PERCENT"),
    initial_sl_value: cfgNum(strategy, "initial_sl_value", 1),
    initial_sl_candle_count: cfgNum(strategy, "initial_sl_candle_count", 1),
    trailing_sl_mode: cfgStr(strategy, "trailing_sl_mode", "POINTS"),
    trailing_sl_every: cfgNum(strategy, "trailing_sl_every", 1),
    trailing_sl_by: cfgNum(strategy, "trailing_sl_by", 1),
    trailing_sl_candle_count: cfgNum(strategy, "trailing_sl_candle_count", 1),
    target_mode: cfgStr(strategy, "target_mode", "PERCENT"),
    target_value: cfgNum(strategy, "target_value", 15),
    target_trailing_enabled: cfgBool(strategy, "target_trailing_enabled", true),
    profit_trail_mode: cfgStr(strategy, "profit_trail_mode", "PERCENT"),
    profit_trail_every: cfgNum(strategy, "profit_trail_every", 5),
    profit_lock_mode: cfgStr(strategy, "profit_lock_mode", "POINTS"),
    profit_lock_by: cfgNum(strategy, "profit_lock_by", 1),
    reentry_enabled: cfgBool(strategy, "reentry_enabled", true),
    max_reentries: cfgNum(strategy, "max_reentries", 10),
    paper_brokerage_per_order: cfgNum(strategy, "paper_brokerage_per_order", 20),
    paper_other_charges_pct: cfgNum(strategy, "paper_other_charges_pct", 0.05),
    paper_slippage_bps: cfgNum(strategy, "paper_slippage_bps", 0),
  });

  const set = (k: string, v: string | number | boolean) => setForm((f) => ({ ...f, [k]: v }));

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
            <SelField label="Execution timeframe" value={form.timeframe} options={TF} onChange={(v) => set("timeframe", v)} />
            <NumField label="Capital (₹)" value={form.capital} step="1" onChange={(n) => set("capital", n)} />
            <NumField label="Fractal bars (WF)" value={form.fractal_bars} step="1" onChange={(n) => set("fractal_bars", n)} />
          </Section>

          <Section title="Per-action timeframes">
            <SelField label="Entry" value={form.entry_timeframe} options={TF} onChange={(v) => set("entry_timeframe", v)} />
            <SelField label="Stop loss" value={form.sl_timeframe} options={TF} onChange={(v) => set("sl_timeframe", v)} />
            <SelField label="Trailing" value={form.trailing_timeframe} options={TF} onChange={(v) => set("trailing_timeframe", v)} />
            <SelField label="Target" value={form.target_timeframe} options={TF} onChange={(v) => set("target_timeframe", v)} />
            <SelField label="Re-entry reset" value={form.reentry_timeframe} options={TF} onChange={(v) => set("reentry_timeframe", v)} />
          </Section>

          <Section title="Initial stop loss">
            <SelField label="Mode" value={form.initial_sl_mode} options={slModes} onChange={(v) => set("initial_sl_mode", v)} />
            <NumField label="Value" value={form.initial_sl_value} onChange={(n) => set("initial_sl_value", n)} />
            <NumField label="Candle count (N)" value={form.initial_sl_candle_count} step="1" onChange={(n) => set("initial_sl_candle_count", n)} />
          </Section>

          <Section title="Trailing stop">
            <SelField label="Mode" value={form.trailing_sl_mode} options={trailModes} onChange={(v) => set("trailing_sl_mode", v)} />
            <NumField label="Every" value={form.trailing_sl_every} onChange={(n) => set("trailing_sl_every", n)} />
            <NumField label="Move by" value={form.trailing_sl_by} onChange={(n) => set("trailing_sl_by", n)} />
            <NumField label="Candle count (N)" value={form.trailing_sl_candle_count} step="1" onChange={(n) => set("trailing_sl_candle_count", n)} />
          </Section>

          <Section title="Target & profit lock">
            <SelField label="Target mode" value={form.target_mode} options={["PERCENT", "POINTS"]} onChange={(v) => set("target_mode", v)} />
            <NumField label="Target value" value={form.target_value} onChange={(n) => set("target_value", n)} />
            <ToggleField label="Trail after target" value={form.target_trailing_enabled} onChange={(v) => set("target_trailing_enabled", v)} />
            <SelField label="Profit-trail mode" value={form.profit_trail_mode} options={["PERCENT", "POINTS"]} onChange={(v) => set("profit_trail_mode", v)} />
            <NumField label="Trail every (above target)" value={form.profit_trail_every} onChange={(n) => set("profit_trail_every", n)} />
            <SelField label="Lock mode" value={form.profit_lock_mode} options={["POINTS", "PERCENT"]} onChange={(v) => set("profit_lock_mode", v)} />
            <NumField label="Lock by" value={form.profit_lock_by} onChange={(n) => set("profit_lock_by", n)} />
          </Section>

          <Section title="Re-entry & rounding">
            <ToggleField label="Allow re-entry" value={form.reentry_enabled} onChange={(v) => set("reentry_enabled", v)} />
            <NumField label="Max re-entries" value={form.max_reentries} step="1" onChange={(n) => set("max_reentries", n)} />
            <ToggleField label="Apply price rounding" value={form.apply_price_rounding} onChange={(v) => set("apply_price_rounding", v)} />
          </Section>

          <Section title="Paper costs">
            <NumField label="Brokerage / order (₹)" value={form.paper_brokerage_per_order} onChange={(n) => set("paper_brokerage_per_order", n)} />
            <NumField label="Other charges %" value={form.paper_other_charges_pct} onChange={(n) => set("paper_other_charges_pct", n)} />
            <NumField label="Slippage (bps)" value={form.paper_slippage_bps} onChange={(n) => set("paper_slippage_bps", n)} />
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
