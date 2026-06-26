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
import { useSymbolSearch } from "@/lib/queries";
import type { Strategy, SymbolRecord } from "@/lib/types";

const EXCHANGES = ["ALL", "NSE", "BSE", "MCX"];

interface Props {
  template: Strategy;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onDeploy: (body: Record<string, unknown>) => void;
}

export function DeployDialog({ template, open, onOpenChange, onDeploy }: Props) {
  const [symbol, setSymbol] = useState("");
  const [instrumentName, setInstrumentName] = useState("");
  const [expiry, setExpiry] = useState("");
  const [strike, setStrike] = useState("");
  const [optionType, setOptionType] = useState("");
  const [search, setSearch] = useState("");
  const [exchange, setExchange] = useState("ALL");
  const [showResults, setShowResults] = useState(false);
  const { data: results = [] } = useSymbolSearch(search, "ALL", exchange);

  const pick = (r: SymbolRecord) => {
    setSymbol(r.symbol);
    setInstrumentName(r.name);
    setExpiry(r.expiry ?? "");
    setStrike(r.strike != null ? String(r.strike) : "");
    setOptionType(r.option_type ?? "");
    setSearch(r.symbol);
    setShowResults(false);
  };

  const submit = () => {
    if (!symbol.trim()) return;
    onDeploy({
      symbol: symbol.trim(),
      instrument_name: instrumentName.trim() || null,
      expiry: expiry || null,
      strike: strike ? Number(strike) : null,
      option_type: optionType || null,
    });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Deploy “{template.name}”</DialogTitle>
          <DialogDescription>Assign this template to a broker instrument to start trading it.</DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-1.5">
            <Label>Exchange</Label>
            <Select value={exchange} onValueChange={setExchange}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>{EXCHANGES.map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent>
            </Select>
          </div>
          <div className="relative grid gap-1.5">
            <Label htmlFor="symsearch">Search instrument</Label>
            <Input
              id="symsearch"
              placeholder="Type RELIANCE, NIFTY 23500 CE, CRUDEOIL…"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setShowResults(true);
              }}
              autoFocus
            />
            {showResults && results.length > 0 && (
              <div className="absolute top-full z-10 mt-1 max-h-56 w-full overflow-auto rounded-md border bg-popover shadow-md">
                {results.map((r) => (
                  <button
                    key={`${r.segment}:${r.symbol}`}
                    type="button"
                    className="flex w-full flex-col items-start gap-0.5 px-3 py-2 text-left text-sm hover:bg-accent"
                    onClick={() => pick(r)}
                  >
                    <span className="tabular text-xs font-medium">{r.symbol}</span>
                    <span className="text-[11px] text-muted-foreground">
                      {r.name}
                      {r.expiry ? ` · ${r.expiry}` : ""}
                      {r.option_type ? ` · ${r.strike} ${r.option_type}` : ""}
                    </span>
                  </button>
                ))}
              </div>
            )}
            <p className="text-[11px] text-muted-foreground">
              Needs the symbol master (Symbols → Refresh). You can also paste a broker symbol below.
            </p>
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="symbol">Broker symbol *</Label>
            <Input
              id="symbol"
              placeholder="NSE:NIFTY2661623500CE"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
            />
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="iname">Instrument name</Label>
            <Input
              id="iname"
              placeholder="NIFTY 16 Jun 26 23500 CE"
              value={instrumentName}
              onChange={(e) => setInstrumentName(e.target.value)}
            />
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div className="grid gap-1.5">
              <Label htmlFor="expiry">Expiry</Label>
              <Input id="expiry" type="date" value={expiry} onChange={(e) => setExpiry(e.target.value)} />
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="strike">Strike</Label>
              <Input id="strike" type="number" value={strike} onChange={(e) => setStrike(e.target.value)} />
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="otype">Type</Label>
              <Input id="otype" placeholder="CE / PE" value={optionType} onChange={(e) => setOptionType(e.target.value)} />
            </div>
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button onClick={submit} disabled={!symbol.trim()}>
            Deploy
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
