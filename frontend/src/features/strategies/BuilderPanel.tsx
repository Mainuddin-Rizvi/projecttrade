import { useMemo, useState } from "react";
import { Plus, Trash2, X } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useBuilderCatalog, useSymbolSearch, useAccountMetrics } from "@/lib/queries";
import type { SymbolRecord } from "@/lib/types";
import {
  StrategyRuleSections,
  stateToPayload,
  emptyRule,
  type RuleSectionsState,
} from "./StrategyForm";

interface Props {
  onClose: () => void;
  onCreate: (body: Record<string, unknown>) => void;
}

interface Condition {
  source: string;
  indicator: string;
  field: string;
  operator: string;
  value: string;
  tfValue: number;
  tfUnit: string;
}

const blankCondition = (): Condition => ({
  source: "INDICATOR", indicator: "RSI", field: "VALUE", operator: "CROSSES_ABOVE",
  value: "60", tfValue: 5, tfUnit: "MIN",
});

const initialState = (): RuleSectionsState => ({
  timeframe_value: 5, timeframe_unit: "MIN", capital: 50000, mode: "PAPER",
  entry_order_type: "LIMIT", fractal_bars: 2,
  apply_price_rounding: true,
  stop_loss: emptyRule({ mode: "SWING_LOW", value: 1, basis: "PERCENT" }),
  trailing_stop: emptyRule({ enabled: true, mode: "SWING_LOW", value: 1, by: 1, basis: "FIXED" }),
  targets: [emptyRule({ mode: "PERCENT", value: 15 })],
  profit_trailing: emptyRule({ enabled: false, mode: "PERCENT", value: 5, by: 1 }),
});

const UNITS = ["SEC", "MIN", "DAILY", "WEEKLY", "MONTHLY"];

export function BuilderPanel({ onClose, onCreate }: Props) {
  const { data: catalog } = useBuilderCatalog();
  const operators = catalog?.operators ?? ["CROSSES_ABOVE", "CROSSES_BELOW", "GREATER_THAN", "LESS_THAN", "EQUALS", "BREAKS_ABOVE", "BREAKS_BELOW"];
  const indicators = catalog?.indicators ?? [];
  const candleFields = catalog?.candle_fields ?? ["OPEN", "HIGH", "LOW", "CLOSE", "VOLUME"];
  const exchanges = catalog?.exchanges ?? ["ALL", "NSE", "BSE", "MCX"];

  const { data: accountRows = [] } = useAccountMetrics();
  const [name, setName] = useState("");
  const [brokerAccountId, setBrokerAccountId] = useState("");
  const [symbol, setSymbol] = useState("");
  const [search, setSearch] = useState("");
  const [exchange, setExchange] = useState("ALL");
  const [showResults, setShowResults] = useState(false);
  const { data: results = [] } = useSymbolSearch(search, "ALL", exchange);
  const [logic, setLogic] = useState("ALL");
  const [conditions, setConditions] = useState<Condition[]>([blankCondition()]);
  const [rules, setRules] = useState<RuleSectionsState>(initialState);
  const [autoStart, setAutoStart] = useState(false);

  const catalogModes = useMemo(
    () => ({
      stop_loss_modes: catalog?.stop_loss_modes ?? [],
      trailing_modes: catalog?.trailing_modes ?? [],
      target_modes: catalog?.target_modes ?? [],
      profit_lock_modes: catalog?.profit_lock_modes ?? [],
    }),
    [catalog]
  );

  const pickSymbol = (r: SymbolRecord) => {
    setSymbol(r.symbol);
    setSearch(r.symbol);
    setShowResults(false);
  };

  const updateCond = (i: number, patch: Partial<Condition>) =>
    setConditions((cs) => cs.map((c, idx) => (idx === i ? { ...c, ...patch } : c)));

  const submit = () => {
    if (name.trim().length < 3 || symbol.trim().length < 3) return;
    const payload = stateToPayload(rules);
    onCreate({
      name: name.trim(),
      symbol: symbol.trim(),
      broker_account_id: brokerAccountId,
      capital: payload.capital,
      mode: payload.mode,
      execution_timeframe_value: payload.timeframe_value,
      execution_timeframe_unit: payload.timeframe_unit,
      condition_logic: logic,
      conditions: conditions.map((c) => ({
        source: c.source,
        indicator: c.source === "INDICATOR" ? c.indicator : "",
        field: c.source === "CANDLE" ? c.field : (indicators.find((x) => x.id === c.indicator)?.fields[0] ?? "VALUE"),
        operator: c.operator,
        value: Number(c.value),
        timeframe_value: c.tfValue,
        timeframe_unit: c.tfUnit,
        parameters: {},
      })),
      entry_order_type: payload.entry_order_type,
      fractal_bars: payload.fractal_bars,
      stop_loss: payload.stop_loss,
      trailing_stop: payload.trailing_stop,
      targets: payload.targets,
      profit_trailing: payload.profit_trailing,
      trailing_target: payload.trailing_target,
      profit_lock: payload.profit_lock,
      apply_price_rounding: payload.apply_price_rounding,
      auto_start_paper: autoStart,
    });
  };

  return (
    <Card className="border-primary/40 ring-1 ring-primary/20">
      <CardHeader className="flex flex-row items-center justify-between border-b">
        <div>
          <CardTitle>Build a new strategy</CardTitle>
          <p className="text-xs text-muted-foreground">
            The rule sections below are identical to the Configure screen.
          </p>
        </div>
        <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close">
          <X className="h-4 w-4" />
        </Button>
      </CardHeader>
      <CardContent className="space-y-3 pt-5">
        {/* Identity + symbol search */}
        <div className="space-y-3 rounded-md border p-3">
          <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Strategy</span>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="grid gap-1">
              <Label className="text-[10px]">Name</Label>
              <Input className="h-8" value={name} onChange={(e) => setName(e.target.value)} placeholder="My strategy" />
            </div>
            <div className="grid gap-1">
              <Label className="text-[10px]">Exchange</Label>
              <Select value={exchange} onValueChange={setExchange}>
                <SelectTrigger className="h-8"><SelectValue /></SelectTrigger>
                <SelectContent>{exchanges.map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div className="grid gap-1 sm:col-span-2">
              <Label className="text-[10px]">Broker account (who runs it)</Label>
              <Select value={brokerAccountId || "__default__"} onValueChange={(v) => setBrokerAccountId(v === "__default__" ? "" : v)}>
                <SelectTrigger className="h-8"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="__default__">Default account</SelectItem>
                  {accountRows.map((a) => <SelectItem key={a.account_id} value={a.account_id}>{a.username} · {a.broker}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
          </div>
          <div className="relative grid gap-1">
            <Label className="text-[10px]">Search instrument (NSE / BSE / MCX)</Label>
            <Input className="h-8" placeholder="Type RELIANCE, NIFTY 23500 CE, CRUDEOIL…"
              value={search}
              onChange={(e) => { setSearch(e.target.value); setSymbol(e.target.value); setShowResults(true); }} />
            {showResults && results.length > 0 && (
              <div className="absolute top-full z-10 mt-1 max-h-56 w-full overflow-auto rounded-md border bg-popover shadow-md">
                {results.map((r) => (
                  <button key={`${r.segment}:${r.symbol}`} type="button"
                    className="flex w-full flex-col items-start gap-0.5 px-3 py-2 text-left text-sm hover:bg-accent"
                    onClick={() => pickSymbol(r)}>
                    <span className="tabular text-xs font-medium">{r.symbol}</span>
                    <span className="text-[11px] text-muted-foreground">
                      {r.name}{r.expiry ? ` · ${r.expiry}` : ""}{r.option_type ? ` · ${r.strike} ${r.option_type}` : ""}
                    </span>
                  </button>
                ))}
              </div>
            )}
            <p className="text-[11px] text-muted-foreground">Selected symbol: <span className="tabular font-medium text-foreground">{symbol || "—"}</span></p>
          </div>
        </div>

        {/* Entry conditions */}
        <div className="space-y-2 rounded-md border p-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Entry conditions</span>
            <div className="flex items-center gap-2">
              <span className="text-[10px] text-muted-foreground">Match</span>
              <Select value={logic} onValueChange={setLogic}>
                <SelectTrigger className="h-8 w-20"><SelectValue /></SelectTrigger>
                <SelectContent><SelectItem value="ALL">ALL</SelectItem><SelectItem value="ANY">ANY</SelectItem></SelectContent>
              </Select>
              <Button size="sm" variant="outline" disabled={conditions.length >= 10}
                onClick={() => setConditions((c) => [...c, blankCondition()])}>
                <Plus className="h-3.5 w-3.5" /> Add
              </Button>
            </div>
          </div>
          {conditions.map((c, i) => (
            <div key={i} className="grid grid-cols-2 items-end gap-2 rounded-md bg-muted/40 p-2 sm:grid-cols-3 lg:grid-cols-6">
              <div className="grid gap-0.5">
                <Label className="text-[10px]">Source</Label>
                <Select value={c.source} onValueChange={(v) => updateCond(i, { source: v })}>
                  <SelectTrigger className="h-8"><SelectValue /></SelectTrigger>
                  <SelectContent><SelectItem value="INDICATOR">Indicator</SelectItem><SelectItem value="CANDLE">Candle</SelectItem></SelectContent>
                </Select>
              </div>
              <div className="grid gap-0.5">
                <Label className="text-[10px]">{c.source === "INDICATOR" ? "Indicator" : "Field"}</Label>
                {c.source === "INDICATOR" ? (
                  <Select value={c.indicator} onValueChange={(v) => updateCond(i, { indicator: v })}>
                    <SelectTrigger className="h-8"><SelectValue /></SelectTrigger>
                    <SelectContent>{indicators.map((x) => <SelectItem key={x.id} value={x.id}>{x.label}</SelectItem>)}</SelectContent>
                  </Select>
                ) : (
                  <Select value={c.field} onValueChange={(v) => updateCond(i, { field: v })}>
                    <SelectTrigger className="h-8"><SelectValue /></SelectTrigger>
                    <SelectContent>{candleFields.map((f) => <SelectItem key={f} value={f}>{f}</SelectItem>)}</SelectContent>
                  </Select>
                )}
              </div>
              <div className="grid gap-0.5">
                <Label className="text-[10px]">Operator</Label>
                <Select value={c.operator} onValueChange={(v) => updateCond(i, { operator: v })}>
                  <SelectTrigger className="h-8"><SelectValue /></SelectTrigger>
                  <SelectContent>{operators.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}</SelectContent>
                </Select>
              </div>
              <div className="grid gap-0.5">
                <Label className="text-[10px]">Value</Label>
                <Input className="h-8" value={c.value} onChange={(e) => updateCond(i, { value: e.target.value })} />
              </div>
              <div className="grid gap-0.5">
                <Label className="text-[10px]">Timeframe</Label>
                <div className="flex items-center gap-1">
                  <Input className="h-8 w-12" type="number" min={1} value={c.tfValue} onChange={(e) => updateCond(i, { tfValue: Number(e.target.value) })} />
                  <Select value={c.tfUnit} onValueChange={(v) => updateCond(i, { tfUnit: v })}>
                    <SelectTrigger className="h-8"><SelectValue /></SelectTrigger>
                    <SelectContent>{UNITS.map((u) => <SelectItem key={u} value={u}>{u}</SelectItem>)}</SelectContent>
                  </Select>
                </div>
              </div>
              <div className="flex items-end justify-end">
                <Button size="icon" variant="ghost" className="h-8 w-8" disabled={conditions.length <= 1}
                  onClick={() => setConditions((cs) => cs.filter((_, idx) => idx !== i))}>
                  <Trash2 className="h-4 w-4 text-destructive" />
                </Button>
              </div>
            </div>
          ))}
        </div>

        {/* Shared rule sections (identical to Configure) */}
        <StrategyRuleSections state={rules} onChange={setRules} catalog={catalogModes} />

        <div className="flex items-center justify-between gap-2 border-t pt-4">
          <button type="button"
            className={`h-8 rounded-md border px-3 text-[11px] font-medium ${autoStart ? "bg-primary text-primary-foreground" : "bg-background hover:bg-accent"}`}
            onClick={() => setAutoStart((v) => !v)}>
            Auto-start (paper): {autoStart ? "On" : "Off"}
          </button>
          <div className="flex gap-2">
            <Button variant="ghost" onClick={onClose}>Cancel</Button>
            <Button onClick={submit} disabled={name.trim().length < 3 || symbol.trim().length < 3}>Create strategy</Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
