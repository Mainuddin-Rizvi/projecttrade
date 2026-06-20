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
import type { Strategy } from "@/lib/types";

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
            <Label htmlFor="symbol">Broker symbol *</Label>
            <Input
              id="symbol"
              placeholder="NSE:NIFTY2661623500CE"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
              autoFocus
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
