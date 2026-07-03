/**
 * Shared strategy rule editor — used identically by the Strategy Builder and the
 * Configure panel.
 *
 * Layout follows the client's spec: every rule is ONE horizontal row of joined
 * boxes —
 *   Stop Loss        [Mode ▾][Value ⟨auto unit⟩][Buffer ⟨%|Pt|Rnd↑⟩][Order ▾]
 *   Trailing SL      [Mode ▾][Trail every][Move by][Buffer][Order ▾]   (up to 1st target)
 *   Target 1..n      [Mode ▾][Value ⟨auto unit⟩][Buffer][Order ▾][Qty %]
 *   Profit Trailing  [Mode ▾][Trail every][Lock by][Buffer][Order ▾]   (after 1st target)
 *
 * The Value box's unit is auto-detected from the Mode: PERCENT → "%", POINTS →
 * "Pt", any structural/candle mode → a timeframe (value + unit dropdown).
 * The Buffer box is a single signed input with a %/Pt/Rnd↑ unit selector so the
 * level can be nudged up or down (+/-).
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
export const UNIT_LABELS: Record<string, string> = {
  SEC: "Sec", MIN: "Min", DAILY: "Day", WEEKLY: "Week", MONTHLY: "Month",
};

export type BufferUnit = "PERCENT" | "POINTS" | "ROUND_UP";
export type OrderTypeOption = "LIMIT" | "MARKET";

const BUFFER_UNITS: { id: BufferUnit; label: string }[] = [
  { id: "PERCENT", label: "%" },
  { id: "POINTS", label: "Pt" },
  { id: "ROUND_UP", label: "Rnd↑" },
];

export const ORDER_TYPES: OrderTypeOption[] = ["LIMIT", "MARKET"];

export const CAPITAL_PRESETS = [10000, 25000, 50000, 100000, 200000, 500000, 1000000];
const capitalLabel = (v: number) =>
  v >= 100000 ? `₹${v / 100000}L` : `₹${v / 1000}K`;

export interface RuleValue {
  enabled: boolean;
  mode: string;
  value: number;   // %/Pt value; "trail every" for trailing rows
  by: number;      // "move/lock by" for trailing rows
  basis: "PERCENT" | "FIXED";
  tfValue: number;
  tfUnit: string;
  round_off: boolean;
  buffer: number;              // signed — allows +/- adjustment of the level
  buffer_unit: BufferUnit;
  order_type: OrderTypeOption;
  qty_pct: number;             // targets only: % of position booked at this level
}

export interface RuleSectionsState {
  timeframe_value: number;
  timeframe_unit: string;
  capital: number;
  mode: "PAPER" | "LIVE";
  entry_order_type: OrderTypeOption;
  fractal_bars: number;
  apply_price_rounding: boolean;
  stop_loss: RuleValue;
  trailing_stop: RuleValue;
  targets: RuleValue[];
  /** Merged Profit Trailing / Lock (single section — starts after 1st target). */
  profit_trailing: RuleValue;
}

const rule = (over: Partial<RuleValue> = {}): RuleValue => ({
  enabled: true, mode: "PERCENT", value: 1, by: 1, basis: "PERCENT",
  tfValue: 1, tfUnit: "MIN", round_off: false,
  buffer: 0, buffer_unit: "POINTS", order_type: "LIMIT", qty_pct: 100,
  ...over,
});

/** Structural/candle modes take their reference from a timeframe, not a number. */
const isStructuralMode = (mode: string) => mode !== "PERCENT" && mode !== "POINTS";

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
const str = (c: Cfg, k: string, d: string) => (typeof c[k] === "string" ? (c[k] as string) : d);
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
      buffer: num(box, "buffer", flat.buffer ?? 0),
      buffer_unit: ((box.buffer_unit as BufferUnit) ?? flat.buffer_unit ?? "POINTS"),
      order_type: ((box.order_type as OrderTypeOption) ?? flat.order_type ?? "LIMIT"),
      qty_pct: num(box, "qty_pct", flat.qty_pct ?? 100),
    });
  }
  return rule(flat);
}

/** Build the editor state from a strategy's stored config (handles the new
 *  structured boxes, the previous editor's boxes and the legacy flat keys). */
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
  // Merged Profit Trailing: prefer the new box; fall back to the old separate
  // profit_lock + trailing_target boxes / flat keys.
  const oldLock = obj(c, "profit_lock");
  const oldTrail = obj(c, "trailing_target");
  const profitTrailing = obj(c, "profit_trailing") ?? (oldLock ? {
    ...oldLock,
    enabled: (oldTrail?.enabled ?? c.target_trailing_enabled) === true,
    mode: (c.profit_trail_mode as string) ?? oldLock.mode ?? "PERCENT",
    value: num(c, "profit_trail_every", num(oldLock, "trail_every", 5)),
    by: num(c, "profit_lock_by", num(oldLock, "value", 1)),
  } : null);
  return {
    timeframe_value: num(c, "timeframe_value", tf.value),
    timeframe_unit: (c.timeframe_unit as string) ?? tf.unit,
    capital: opts.capital,
    mode: opts.mode === "LIVE" ? "LIVE" : "PAPER",
    entry_order_type: (str(c, "entry_order_type", "LIMIT") as OrderTypeOption),
    fractal_bars: num(c, "fractal_bars", 2),
    apply_price_rounding: apply,
    stop_loss: ruleFromBoxOrFlat(obj(c, "stop_loss"), {
      mode: (c.initial_sl_mode as string) ?? "PERCENT", value: num(c, "initial_sl_value", 1),
      basis: c.initial_sl_mode === "POINTS" ? "FIXED" : "PERCENT", round_off: apply,
      order_type: (str(c, "sl_order_type", "LIMIT") as OrderTypeOption),
    }),
    trailing_stop: ruleFromBoxOrFlat(obj(c, "trailing_stop"), {
      mode: (c.trailing_sl_mode as string) ?? "POINTS", value: num(c, "trailing_sl_every", 1),
      by: num(c, "trailing_sl_by", 1), basis: c.trailing_sl_mode === "PERCENT" ? "PERCENT" : "FIXED",
      round_off: apply,
      order_type: (str(c, "tsl_order_type", "LIMIT") as OrderTypeOption),
    }),
    targets: targetsRaw && targetsRaw.length
      ? targetsRaw.map((t) => ruleFromBoxOrFlat(t, {}))
      : [rule({ mode: (c.target_mode as string) ?? "PERCENT", value: num(c, "target_value", 15),
               basis: c.target_mode === "POINTS" ? "FIXED" : "PERCENT", round_off: apply,
               order_type: (str(c, "target_order_type", "LIMIT") as OrderTypeOption) })],
    profit_trailing: profitTrailing
      ? ruleFromBoxOrFlat(profitTrailing, {})
      : rule({ enabled: false, mode: "PERCENT", value: 5, by: 1 }),
  };
}

const ruleToApi = (r: RuleValue) => ({
  enabled: r.enabled, mode: r.mode, value: r.value, by: r.by,
  basis: r.mode === "PERCENT" ? "PERCENT" : "FIXED",
  timeframe_value: r.tfValue, timeframe_unit: r.tfUnit, round_off: r.round_off,
  buffer: r.buffer, buffer_unit: r.buffer_unit,
  order_type: r.order_type, qty_pct: r.qty_pct,
});

/** Serialize editor state into the backend advanced-config / builder payload. */
export function stateToPayload(s: RuleSectionsState) {
  const pt = ruleToApi(s.profit_trailing);
  return {
    timeframe_value: s.timeframe_value,
    timeframe_unit: s.timeframe_unit,
    capital: s.capital,
    mode: s.mode,
    entry_order_type: s.entry_order_type,
    fractal_bars: s.fractal_bars,
    apply_price_rounding: s.apply_price_rounding,
    stop_loss: ruleToApi(s.stop_loss),
    trailing_stop: ruleToApi(s.trailing_stop),
    targets: s.targets.map(ruleToApi),
    profit_trailing: pt,
    // Backwards-compatible aliases for the previous separate sections.
    trailing_target: { ...pt },
    profit_lock: { ...pt, trail_mode: pt.mode, trail_every: pt.value, value: pt.by },
  };
}

export const emptyRule = rule;

// ---------------------------------------------------------------------------
// Joined single-box building blocks
// ---------------------------------------------------------------------------

/** One bordered box: borderless input on the left, unit/suffix on the right. */
function JoinedBox({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={cn("flex h-9 items-stretch overflow-hidden rounded-md border bg-background", className)}>
      {children}
    </div>
  );
}

const boxInput =
  "h-full w-full min-w-0 border-0 bg-transparent px-2 text-sm shadow-none outline-none focus-visible:ring-0";

function NumberCell({ value, onChange, disabled, step = "0.01", width = "w-20" }: {
  value: number; onChange: (v: number) => void; disabled?: boolean; step?: string; width?: string;
}) {
  return (
    <input type="number" step={step} value={value} disabled={disabled}
      className={cn(boxInput, width, "tabular")}
      onChange={(e) => onChange(Number(e.target.value))} />
  );
}

/** Static unit tag shown at the right edge of a JoinedBox ("%", "Pt", "% Qty"). */
function UnitTag({ label }: { label: string }) {
  return (
    <span className="flex select-none items-center border-l bg-muted px-2 text-[11px] font-medium text-muted-foreground">
      {label}
    </span>
  );
}

/** Value box whose unit follows the selected mode (auto-detectable unit). */
function ValueBox({ rule: r, onChange, disabled, label = "Value" }: {
  rule: RuleValue; onChange: (patch: Partial<RuleValue>) => void; disabled?: boolean; label?: string;
}) {
  const structural = isStructuralMode(r.mode);
  return (
    <div className="grid gap-0.5">
      <Label className="text-[10px]">{structural ? "Timeframe" : label}</Label>
      <JoinedBox>
        {structural ? (
          <>
            <NumberCell value={r.tfValue} step="1" width="w-14" disabled={disabled}
              onChange={(v) => onChange({ tfValue: v })} />
            <Select value={r.tfUnit} onValueChange={(v) => onChange({ tfUnit: v })} disabled={disabled}>
              <SelectTrigger className="h-full w-[76px] rounded-none border-0 border-l bg-muted text-[11px] shadow-none focus:ring-0">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {UNITS.map((u) => <SelectItem key={u} value={u}>{UNIT_LABELS[u]}</SelectItem>)}
              </SelectContent>
            </Select>
          </>
        ) : (
          <>
            <NumberCell value={r.value} disabled={disabled} onChange={(v) => onChange({ value: v })} />
            <UnitTag label={r.mode === "PERCENT" ? "%" : "Pt"} />
          </>
        )}
      </JoinedBox>
    </div>
  );
}

/** Single buffer box: signed value + %/Pt/Rnd↑ selector (supports +/-). */
function BufferBox({ rule: r, onChange, disabled }: {
  rule: RuleValue; onChange: (patch: Partial<RuleValue>) => void; disabled?: boolean;
}) {
  return (
    <div className="grid gap-0.5">
      <Label className="text-[10px]">Buffer (±)</Label>
      <JoinedBox>
        <NumberCell value={r.buffer} disabled={disabled || r.buffer_unit === "ROUND_UP"}
          onChange={(v) => onChange({ buffer: v })} />
        <div className="flex items-stretch border-l">
          {BUFFER_UNITS.map((u) => (
            <button key={u.id} type="button" disabled={disabled}
              className={cn("px-1.5 text-[10px] font-medium",
                r.buffer_unit === u.id ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground hover:bg-accent")}
              onClick={() => onChange({ buffer_unit: u.id })}>
              {u.label}
            </button>
          ))}
        </div>
      </JoinedBox>
    </div>
  );
}

function OrderTypeBox({ value, onChange, disabled, label = "Order" }: {
  value: OrderTypeOption; onChange: (v: OrderTypeOption) => void; disabled?: boolean; label?: string;
}) {
  return (
    <div className="grid gap-0.5">
      <Label className="text-[10px]">{label}</Label>
      <Select value={value} onValueChange={(v) => onChange(v as OrderTypeOption)} disabled={disabled}>
        <SelectTrigger className="h-9 w-[92px]"><SelectValue /></SelectTrigger>
        <SelectContent>
          {ORDER_TYPES.map((o) => <SelectItem key={o} value={o}>{o === "LIMIT" ? "Limit" : "Market"}</SelectItem>)}
        </SelectContent>
      </Select>
    </div>
  );
}

// ---------------------------------------------------------------------------
// RuleRow — one rule as a single horizontal row of joined boxes.
// ---------------------------------------------------------------------------
export function RuleRow({
  title, hint, value, modes, onChange, showEnabled = false, trailing = false,
  showQty = false, onRemove,
}: {
  title: string;
  hint?: string;
  value: RuleValue;
  modes: ModeOption[];
  onChange: (v: RuleValue) => void;
  /** Adds the ON/OFF switch (trailing rows). */
  showEnabled?: boolean;
  /** Trailing layout: [Trail every][Move by] instead of the single value box. */
  trailing?: boolean;
  /** Adds the Qty % box (targets). */
  showQty?: boolean;
  onRemove?: () => void;
}) {
  const set = (patch: Partial<RuleValue>) => onChange({ ...value, ...patch });
  const disabled = showEnabled && !value.enabled;
  const structural = isStructuralMode(value.mode);
  const unitLabel = value.mode === "PERCENT" ? "%" : "Pt";

  return (
    <div className={cn("space-y-1.5 rounded-md border p-3", disabled && "opacity-60")}>
      <div className="flex items-center justify-between">
        <div className="flex items-baseline gap-2">
          <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{title}</span>
          {hint && <span className="text-[10px] text-muted-foreground">{hint}</span>}
        </div>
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

      <div className="flex flex-wrap items-end gap-2">
        {/* 1 — Mode / Type */}
        <div className="grid min-w-[180px] flex-1 gap-0.5">
          <Label className="text-[10px]">Mode / Type</Label>
          <Select value={value.mode} onValueChange={(v) => set({ mode: v })} disabled={disabled}>
            <SelectTrigger className="h-9"><SelectValue /></SelectTrigger>
            <SelectContent>
              {modes.map((m) => <SelectItem key={m.id} value={m.id}>{m.label}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>

        {/* 2 — Trail every (trailing rows only) */}
        {trailing && !structural && (
          <div className="grid gap-0.5">
            <Label className="text-[10px]">Trail every</Label>
            <JoinedBox>
              <NumberCell value={value.value} disabled={disabled} onChange={(v) => set({ value: v })} />
              <UnitTag label={`${unitLabel} ↑`} />
            </JoinedBox>
          </div>
        )}

        {/* 3 — Value / timeframe with auto unit */}
        {trailing ? (
          structural ? (
            <ValueBox rule={value} onChange={set} disabled={disabled} />
          ) : (
            <div className="grid gap-0.5">
              <Label className="text-[10px]">Move by</Label>
              <JoinedBox>
                <NumberCell value={value.by} disabled={disabled} onChange={(v) => set({ by: v })} />
                <UnitTag label={unitLabel} />
              </JoinedBox>
            </div>
          )
        ) : (
          <ValueBox rule={value} onChange={set} disabled={disabled} />
        )}

        {/* 4 — Buffer */}
        <BufferBox rule={value} onChange={set} disabled={disabled} />

        {/* 5 — Order type */}
        <OrderTypeBox value={value.order_type} onChange={(v) => set({ order_type: v })} disabled={disabled} />

        {/* 6 — Qty % (targets) */}
        {showQty && (
          <div className="grid gap-0.5">
            <Label className="text-[10px]">Qty</Label>
            <JoinedBox>
              <NumberCell value={value.qty_pct} step="1" width="w-14" disabled={disabled}
                onChange={(v) => set({ qty_pct: v })} />
              <UnitTag label="% Qty" />
            </JoinedBox>
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Shared rule sections — rendered identically inside Builder and Configure.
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
  const qtyTotal = state.targets.reduce((sum, t) => sum + (t.enabled ? t.qty_pct : 0), 0);

  return (
    <div className="space-y-3">
      {/* Execution */}
      <div className="space-y-2 rounded-md border p-3">
        <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Execution</span>
        <div className="flex flex-wrap items-end gap-2">
          <div className="grid gap-0.5">
            <Label className="text-[10px]">Time frame</Label>
            <JoinedBox>
              <NumberCell value={state.timeframe_value} step="1" width="w-14"
                onChange={(v) => set({ timeframe_value: v })} />
              <Select value={state.timeframe_unit} onValueChange={(v) => set({ timeframe_unit: v })}>
                <SelectTrigger className="h-full w-[80px] rounded-none border-0 border-l bg-muted text-[11px] shadow-none focus:ring-0">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {UNITS.map((u) => <SelectItem key={u} value={u}>{UNIT_LABELS[u]}</SelectItem>)}
                </SelectContent>
              </Select>
            </JoinedBox>
          </div>
          <div className="grid gap-0.5">
            <Label className="text-[10px]">Capital (₹)</Label>
            <JoinedBox>
              <NumberCell value={state.capital} step="1000" width="w-24"
                onChange={(v) => set({ capital: v })} />
              <Select
                value={CAPITAL_PRESETS.includes(state.capital) ? String(state.capital) : "CUSTOM"}
                onValueChange={(v) => v !== "CUSTOM" && set({ capital: Number(v) })}>
                <SelectTrigger className="h-full w-[72px] rounded-none border-0 border-l bg-muted text-[11px] shadow-none focus:ring-0">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {!CAPITAL_PRESETS.includes(state.capital) && <SelectItem value="CUSTOM">Custom</SelectItem>}
                  {CAPITAL_PRESETS.map((p) => <SelectItem key={p} value={String(p)}>{capitalLabel(p)}</SelectItem>)}
                </SelectContent>
              </Select>
            </JoinedBox>
          </div>
          <OrderTypeBox label="Entry order" value={state.entry_order_type}
            onChange={(v) => set({ entry_order_type: v })} />
          <div className="grid gap-0.5">
            <Label className="text-[10px]">Fractal bars</Label>
            <Input className="h-9 w-16 tabular" type="number" min={1} max={10} value={state.fractal_bars}
              onChange={(e) => set({ fractal_bars: Number(e.target.value) })} />
          </div>
          <div className="grid gap-0.5">
            <Label className="text-[10px]">Execution mode</Label>
            <Select value={state.mode} onValueChange={(v) => set({ mode: v as "PAPER" | "LIVE" })}>
              <SelectTrigger className="h-9 w-[88px]"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="PAPER">Paper</SelectItem>
                <SelectItem value="LIVE">Live</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-0.5">
            <Label className="text-[10px]">Price rounding</Label>
            <button type="button"
              className={cn("h-9 rounded-md border px-3 text-[11px] font-medium",
                state.apply_price_rounding ? "bg-primary text-primary-foreground" : "bg-background hover:bg-accent")}
              onClick={() => set({ apply_price_rounding: !state.apply_price_rounding })}>
              {state.apply_price_rounding ? "On" : "Off"}
            </button>
          </div>
        </div>
      </div>

      <RuleRow title="Stop Loss" value={state.stop_loss} modes={catalog.stop_loss_modes}
        onChange={(v) => set({ stop_loss: v })} />

      <RuleRow title="Trailing Stop Loss" hint="trails only up to the 1st target"
        value={state.trailing_stop} modes={catalog.trailing_modes}
        onChange={(v) => set({ trailing_stop: v })} showEnabled trailing />

      {/* Targets (partial profit booking) */}
      <div className="space-y-2 rounded-md border p-3">
        <div className="flex items-center justify-between">
          <div className="flex items-baseline gap-2">
            <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Targets (partial profit booking)
            </span>
            <span className={cn("text-[10px]", qtyTotal === 100 ? "text-muted-foreground" : "text-destructive")}>
              qty total {qtyTotal}%{qtyTotal !== 100 && " — should be 100%"}
            </span>
          </div>
          <Button size="sm" variant="outline"
            onClick={() => {
              const remaining = Math.max(0, 100 - qtyTotal);
              set({ targets: [...state.targets, emptyRule({ mode: "PERCENT", value: 15, qty_pct: remaining || 100 })] });
            }}>
            <Plus className="h-3.5 w-3.5" /> Add
          </Button>
        </div>
        <div className="space-y-2">
          {state.targets.map((t, i) => (
            <RuleRow key={i} title={`Target ${i + 1}`} value={t} modes={catalog.target_modes} showQty
              onChange={(v) => set({ targets: state.targets.map((x, idx) => (idx === i ? v : x)) })}
              onRemove={state.targets.length > 1 ? () => set({ targets: state.targets.filter((_, idx) => idx !== i) }) : undefined} />
          ))}
        </div>
      </div>

      <RuleRow title="Profit Trailing / Lock" hint="starts after the 1st target is achieved"
        value={state.profit_trailing} modes={catalog.profit_lock_modes}
        onChange={(v) => set({ profit_trailing: v })} showEnabled trailing />
    </div>
  );
}
