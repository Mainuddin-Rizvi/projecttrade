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
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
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

const TIMEFRAMES = ["1m", "3m", "5m", "15m", "30m", "60m", "D", "W", "M"];

export function ConfigureDialog({ strategy, open, onOpenChange, onSave }: Props) {
  const [form, setForm] = useState({
    timeframe: strategy.timeframe || "1m",
    capital: strategy.capital,
    initial_sl_mode: cfgStr(strategy, "initial_sl_mode", "PERCENT"),
    initial_sl_value: cfgNum(strategy, "initial_sl_value", 1),
    trailing_sl_mode: cfgStr(strategy, "trailing_sl_mode", "POINTS"),
    trailing_sl_every: cfgNum(strategy, "trailing_sl_every", 1),
    trailing_sl_by: cfgNum(strategy, "trailing_sl_by", 1),
    target_mode: cfgStr(strategy, "target_mode", "PERCENT"),
    target_value: cfgNum(strategy, "target_value", 15),
    profit_trail_mode: cfgStr(strategy, "profit_trail_mode", "PERCENT"),
    profit_trail_every: cfgNum(strategy, "profit_trail_every", 5),
    profit_lock_mode: cfgStr(strategy, "profit_lock_mode", "POINTS"),
    profit_lock_by: cfgNum(strategy, "profit_lock_by", 1),
  });

  const set = (k: string, v: string | number) => setForm((f) => ({ ...f, [k]: v }));
  const num = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => set(k, Number(e.target.value));

  const Mode = ({ k, options }: { k: keyof typeof form; options: string[] }) => (
    <Select value={form[k] as string} onValueChange={(v) => set(k, v)}>
      <SelectTrigger><SelectValue /></SelectTrigger>
      <SelectContent>
        {options.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}
      </SelectContent>
    </Select>
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Configure “{strategy.name}”</DialogTitle>
          <DialogDescription>
            Stop loss, trailing stop, target and profit-lock rules. Stop the strategy before changing.
          </DialogDescription>
        </DialogHeader>

        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
          <div className="grid gap-1.5">
            <Label>Timeframe</Label>
            <Select value={form.timeframe} onValueChange={(v) => set("timeframe", v)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {TIMEFRAMES.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-1.5">
            <Label>Capital (₹)</Label>
            <Input type="number" value={form.capital} onChange={num("capital")} />
          </div>
          <div />

          <div className="grid gap-1.5">
            <Label>Initial SL mode</Label>
            <Mode k="initial_sl_mode" options={["PERCENT", "POINTS", "SWING_LOW", "SWING_HIGH_CANDLE_LOW"]} />
          </div>
          <div className="grid gap-1.5">
            <Label>Initial SL value</Label>
            <Input type="number" step="0.01" value={form.initial_sl_value} onChange={num("initial_sl_value")} />
          </div>
          <div />

          <div className="grid gap-1.5">
            <Label>Trailing SL mode</Label>
            <Mode k="trailing_sl_mode" options={["POINTS", "PERCENT", "SWING_LOW", "SWING_HIGH_CANDLE_LOW"]} />
          </div>
          <div className="grid gap-1.5">
            <Label>Trail every</Label>
            <Input type="number" step="0.01" value={form.trailing_sl_every} onChange={num("trailing_sl_every")} />
          </div>
          <div className="grid gap-1.5">
            <Label>Trail by</Label>
            <Input type="number" step="0.01" value={form.trailing_sl_by} onChange={num("trailing_sl_by")} />
          </div>

          <div className="grid gap-1.5">
            <Label>Target mode</Label>
            <Mode k="target_mode" options={["PERCENT", "POINTS"]} />
          </div>
          <div className="grid gap-1.5">
            <Label>Target value</Label>
            <Input type="number" step="0.01" value={form.target_value} onChange={num("target_value")} />
          </div>
          <div />

          <div className="grid gap-1.5">
            <Label>Profit-trail mode</Label>
            <Mode k="profit_trail_mode" options={["PERCENT", "POINTS"]} />
          </div>
          <div className="grid gap-1.5">
            <Label>Trail every (above target)</Label>
            <Input type="number" step="0.01" value={form.profit_trail_every} onChange={num("profit_trail_every")} />
          </div>
          <div className="grid gap-1.5">
            <Label>Lock mode / by</Label>
            <div className="flex gap-2">
              <Mode k="profit_lock_mode" options={["POINTS", "PERCENT"]} />
              <Input type="number" step="0.01" value={form.profit_lock_by} onChange={num("profit_lock_by")} />
            </div>
          </div>
        </div>

        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button onClick={() => onSave(form)}>Save configuration</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
