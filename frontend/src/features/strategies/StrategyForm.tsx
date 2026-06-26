/**
 * Shared strategy rule editor — used identically by the Strategy Builder and the
 * Configure/Deployment dialog (same section headings + field groupings).
 *
 * Each rule (Stop Loss / Trailing Stop / Target / Profit Lock) is a single "RuleBox"
 * with: a Mode dropdown, a value input, a Percent/Fixed basis toggle, a value+unit
 * timeframe, and a per-parameter Round-Off toggle. Trailing Stop / Trailing Target
 * also carry an ON/OFF switch.
 */
import { Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { cn } from "@/lib/utils";
import type { ModeOption } from "@/lib/queries";

export const UNITS = ["SEC", "MIN", "DAILY", "WEEKLY", "MONTHLY"];

export interface RuleValue {
  enabled: boolean;
  mode: string;
  value: number;
  by: number;
  basis: "PERCENT" | "FIXED";
  tfValue: number;
  tfUnit: string;
  round_off: boolean;
}

export interface RuleSectionsState {
  timeframe_value: number;
  timeframe_unit: string;
  capital: number;
  mode: "PAPER" | "LIVE";
  apply_price_rounding: boolean;
  stop_loss: RuleValue;
  trailing_stop: RuleValue;
  targets: RuleValue[];
  trailing_target: RuleValue;
  profit_lock: RuleValue;
}

const rule = (over: Partial<RuleValue> = {}): RuleValue => ({
  enabled: true, mode: "PERCENT", value: 1, by: 1, basis: "PERCENT",
  tfValue: 1, tfUnit: "MIN", round_off: false, ...over,
});

/** Parse a canonical timeframe string ("15m", "5s", "D") into value+unit. */
export function parseTimeframe(tf: string | undefined): { value: number; unit: string } {
  if (!tf) return { value: 5, unit: "MIN" };
  if (tf === "D") return { value: 1, unit: "DAILY" };
  if (tf === "W") return { value: 1, unit: "WEEKLY" };
  if (tf === "M") return { value: 1, unit: "MONTHLY" };
  const m = tf.match(/^(\d+)(s|m)$/);
  if (m) return { value: Number(m[1]), unit: m[2] === "s" ? "SEC" : "MIN" };
  return { value: 5, unit: "MIN" };
}

type Cfg = Record<string, unknown>;
const num = (c: Cfg, k: string, d: number) => (typeof c[k] === "number" ? (c[k] as number) : d);
const obj = (c: Cfg, k: string) => (c[k] && typeof c[k] === "object" ? (c[k] as Cfg) : null);

function ruleFromBoxOrFlat(box: Cfg | null, flat: Partial<RuleValue>): RuleValue {
  if (box) {
    return rule({
      enabled: box.enabled !== false,
      mode: (box.mode as string) ?? flat.mode ?? "PERCENT",
      value: num(box, "value", flat.value ?? 1),
      by: num(box, "by", flat.by ?? 1),
      basis: ((box.basis as RuleValue["basis"]) ?? flat.basis ?? "PERCENT"),
      tfValue: num(box, "timeframe_value", flat.tfValue ?? 1),
      tfUnit: (box.timeframe_unit as string) ?? flat.tfUnit ?? "MIN",
      round_off: box.round_off === true || flat.round_off === true,
    });
  }
  return rule(flat);
}

/** Build the editor state from a strategy's stored config (handles both the new
 *  structured boxes and the legacy flat keys used by the built-in SMA strategies). */
export function stateFromConfig(opts: {
  config: Cfg;
  timeframe: string;
  capital: number;
  mode: string;
}): RuleSectionsState {
  const c = opts.config || {};
  const tf = parseTimeframe(opts.timeframe);
  const apply = c.apply_price_rounding === true;
  const targetsRaw = Array.isArray(c.targets) ? (c.targets as Cfg[]) : null;
  return {
    timeframe_value: num(c, "timeframe_value", tf.value),
    timeframe_unit: (c.timeframe_unit as string) ?? tf.unit,
    capital: opts.capital,
    mode: opts.mode === "LIVE" ? "LIVE" : "PAPER",
    apply_price_rounding: apply,
    stop_loss: ruleFromBoxOrFlat(obj(c, "stop_loss"), {
      mode: (c.initial_sl_mode as string) ?? "PERCENT", value: num(c, "initial_sl_value", 1),
      basis: c.initial_sl_mode === "POINTS" ? "FIXED" : "PERCENT", round_off: apply,
    }),
    trailing_stop: ruleFromBoxOrFlat(obj(c, "trailing_stop"), {
      mode: (c.trailing_sl_mode as string) ?? "POINTS", value: num(c, "trailing_sl_every", 1),
      by: num(c, "trailing_sl_by", 1), basis: c.trailing_sl_mode === "PERCENT" ? "PERCENT" : "FIXED",
      round_off: apply,
    }),
    targets: targetsRaw && targetsRaw.length
      ? targetsRaw.map((t) => ruleFromBoxOrFlat(t, {}))
      : [rule({ mode: (c.target_mode as string) ?? "PERCENT", value: num(c, "target_value", 15),
               basis: c.target_mode === "POINTS" ? "FIXED" : "PERCENT", round_off: apply })],
    trailing_target: ruleFromBoxOrFlat(obj(c, "trailing_target"), {
      enabled: c.target_trailing_enabled === true, mode: "PERCENT", value: 5,
    }),
    profit_lock: ruleFromBoxOrFlat(obj(c, "profit_lock"), {
      mode: (c.profit_lock_mode as string) ?? "POINTS", value: num(c, "profit_lock_by", 1),
      basis: "FIXED", round_off: apply,
    }),
  };
}

const ruleToApi = (r: RuleValue) => ({
  enabled: r.enabled, mode: r.mode, value: r.value, by: r.by, basis: r.basis,
  timeframe_value: r.tfValue, timeframe_unit: r.tfUnit, round_off: r.round_off,
});

/** Serialize editor state into the backend advanced-config / builder payload. */
export function stateToPayload(s: RuleSectionsState) {
  return {
    timeframe_value: s.timeframe_value,
    timeframe_unit: s.timeframe_unit,
    capital: s.capital,
    mode: s.mode,
    apply_price_rounding: s.apply_price_rounding,
    stop_loss: ruleToApi(s.stop_loss),
    trailing_stop: ruleToApi(s.trailing_stop),
    targets: s.targets.map(ruleToApi),
    trailing_target: ruleToApi(s.trailing_target),
    profit_lock: ruleToApi(s.profit_lock),
  };
}

export const emptyRule = rule;

// ---------------------------------------------------------------------------
// RuleBox — the single reusable parameter editor.
// ---------------------------------------------------------------------------
export function RuleBox({
  title, value, modes, onChange, showEnabled = false, showBy = false, onRemove,
}: {
  title: string;
  value: RuleValue;
  modes: ModeOption[];
  onChange: (v: RuleValue) => void;
  showEnabled?: boolean;
  showBy?: boolean;
  onRemove?: () => void;
}) {
  const set = (patch: Partial<RuleValue>) => onChange({ ...value, ...patch });
  const disabled = showEnabled && !value.enabled;

  return (
    <div className={cn("space-y-2 rounded-md border p-3", disabled && "opacity-60")}>
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{title}</span>
        <div className="flex items-center gap-2">
          {showEnabled && (
            <div className="flex items-center gap-1.5">
              <span className="text-[10px] text-muted-foreground">{value.enabled ? "ON" : "OFF"}</span>
              <Switch checked={value.enabled} onCheckedChange={(v) => set({ enabled: v })} />
            </div>
          )}
          {onRemove && (
            <Button size="icon" variant="ghost" className="h-6 w-6" onClick={onRemove}>
              <Trash2 className="h-3.5 w-3.5 text-destructive" />
            </Button>
          )}
        </div>
      </div>

      <Select value={value.mode} onValueChange={(v) => set({ mode: v })} disabled={disabled}>
        <SelectTrigger className="h-8"><SelectValue /></SelectTrigger>
        <SelectContent>
          {modes.map((m) => <SelectItem key={m.id} value={m.id}>{m.label}</SelectItem>)}
        </SelectContent>
      </Select>

      <div className="flex flex-wrap items-end gap-2">
        <div className="grid gap-0.5">
          <Label className="text-[10px]">Value</Label>
          <Input className="h-8 w-20" type="number" step="0.01" value={value.value}
            onChange={(e) => set({ value: Number(e.target.value) })} disabled={disabled} />
        </div>
        {showBy && (
          <div className="grid gap-0.5">
            <Label className="text-[10px]">Move by</Label>
            <Input className="h-8 w-20" type="number" step="0.01" value={value.by}
              onChange={(e) => set({ by: Number(e.target.value) })} disabled={disabled} />
          </div>
        )}
        {/* Percent / Fixed basis */}
        <div className="grid gap-0.5">
          <Label className="text-[10px]">Basis</Label>
          <div className="flex h-8 overflow-hidden rounded-md border">
            {(["PERCENT", "FIXED"] as const).map((b) => (
              <button key={b} type="button" disabled={disabled}
                className={cn("px-2 text-[11px] font-medium", value.basis === b ? "bg-primary text-primary-foreground" : "bg-background hover:bg-accent")}
                onClick={() => set({ basis: b })}>
                {b === "PERCENT" ? "%" : "Fixed"}
              </button>
            ))}
          </div>
        </div>
        {/* Unit timeframe */}
        <div className="grid gap-0.5">
          <Label className="text-[10px]">Timeframe</Label>
          <div className="flex items-center gap-1">
            <Input className="h-8 w-14" type="number" min={1} value={value.tfValue}
              onChange={(e) => set({ tfValue: Number(e.target.value) })} disabled={disabled} />
            <Select value={value.tfUnit} onValueChange={(v) => set({ tfUnit: v })} disabled={disabled}>
              <SelectTrigger className="h-8 w-[88px]"><SelectValue /></SelectTrigger>
              <SelectContent>
                {UNITS.map((u) => <SelectItem key={u} value={u}>{u}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
        </div>
        {/* Round-Off */}
        <div className="grid gap-0.5">
          <Label className="text-[10px]">Round-Off</Label>
          <button type="button" disabled={disabled}
            className={cn("h-8 rounded-md border px-3 text-[11px] font-medium",
              value.round_off ? "bg-primary text-primary-foreground" : "bg-background hover:bg-accent")}
            onClick={() => set({ round_off: !value.round_off })}>
            {value.round_off ? "On" : "Off"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Shared rule sections (Execution + SL + Trailing SL + Targets + Trailing Target
// + Profit Lock). Rendered identically inside Builder and Configure.
// ---------------------------------------------------------------------------
export function StrategyRuleSections({
  state, onChange, catalog,
}: {
  state: RuleSectionsState;
  onChange: (s: RuleSectionsState) => void;
  catalog: {
    stop_loss_modes: ModeOption[];
    trailing_modes: ModeOption[];
    target_modes: ModeOption[];
    profit_lock_modes: ModeOption[];
  };
}) {
  const set = (patch: Partial<RuleSectionsState>) => onChange({ ...state, ...patch });

  return (
    <div className="space-y-3">
      {/* Execution */}
      <div className="space-y-2 rounded-md border p-3">
        <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Execution</span>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="grid gap-1">
            <Label className="text-[10px]">Timeframe</Label>
            <div className="flex items-center gap-1">
              <Input className="h-8 w-14" type="number" min={1} value={state.timeframe_value}
                onChange={(e) => set({ timeframe_value: Number(e.target.value) })} />
              <Select value={state.timeframe_unit} onValueChange={(v) => set({ timeframe_unit: v })}>
                <SelectTrigger className="h-8"><SelectValue /></SelectTrigger>
                <SelectContent>{UNITS.map((u) => <SelectItem key={u} value={u}>{u}</SelectItem>)}</SelectContent>
              </Select>
            </div>
          </div>
          <div className="grid gap-1">
            <Label className="text-[10px]">Capital (₹)</Label>
            <Input className="h-8" type="number" value={state.capital}
              onChange={(e) => set({ capital: Number(e.target.value) })} />
          </div>
          <div className="grid gap-1">
            <Label className="text-[10px]">Execution mode</Label>
            <Select value={state.mode} onValueChange={(v) => set({ mode: v as "PAPER" | "LIVE" })}>
              <SelectTrigger className="h-8"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="PAPER">Paper</SelectItem>
                <SelectItem value="LIVE">Live</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-1">
            <Label className="text-[10px]">Apply Price Rounding (global)</Label>
            <button type="button"
              className={cn("h-8 rounded-md border px-3 text-[11px] font-medium",
                state.apply_price_rounding ? "bg-primary text-primary-foreground" : "bg-background hover:bg-accent")}
              onClick={() => set({ apply_price_rounding: !state.apply_price_rounding })}>
              {state.apply_price_rounding ? "On" : "Off"}
            </button>
          </div>
        </div>
      </div>

      <RuleBox title="Stop Loss" value={state.stop_loss} modes={catalog.stop_loss_modes}
        onChange={(v) => set({ stop_loss: v })} />

      <RuleBox title="Trailing Stop Loss" value={state.trailing_stop} modes={catalog.trailing_modes}
        onChange={(v) => set({ trailing_stop: v })} showEnabled showBy />

      {/* Targets (multiple) */}
      <div className="space-y-2 rounded-md border p-3">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Targets</span>
          <Button size="sm" variant="outline"
            onClick={() => set({ targets: [...state.targets, emptyRule({ mode: "PERCENT", value: 15 })] })}>
            <Plus className="h-3.5 w-3.5" /> Add
          </Button>
        </div>
        <div className="space-y-2">
          {state.targets.map((t, i) => (
            <RuleBox key={i} title={`Target ${i + 1}`} value={t} modes={catalog.target_modes}
              onChange={(v) => set({ targets: state.targets.map((x, idx) => (idx === i ? v : x)) })}
              onRemove={state.targets.length > 1 ? () => set({ targets: state.targets.filter((_, idx) => idx !== i) }) : undefined} />
          ))}
        </div>
      </div>

      <RuleBox title="Trailing Target" value={state.trailing_target} modes={catalog.target_modes}
        onChange={(v) => set({ trailing_target: v })} showEnabled />

      <RuleBox title="Profit Lock" value={state.profit_lock} modes={catalog.profit_lock_modes}
        onChange={(v) => set({ profit_lock: v })} showBy />
    </div>
  );
}
