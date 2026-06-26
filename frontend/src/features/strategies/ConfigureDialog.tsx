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
import { useBuilderCatalog } from "@/lib/queries";
import type { Strategy } from "@/lib/types";
import { StrategyRuleSections, stateFromConfig, stateToPayload, type RuleSectionsState } from "./StrategyForm";

interface Props {
  strategy: Strategy;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSave: (body: Record<string, unknown>) => void;
}

const FALLBACK = {
  stop_loss_modes: [{ id: "PERCENT", label: "Percent" }, { id: "POINTS", label: "Fixed (points)" }],
  trailing_modes: [{ id: "PERCENT", label: "Percent" }, { id: "POINTS", label: "Fixed (points)" }],
  target_modes: [{ id: "PERCENT", label: "Percent" }, { id: "POINTS", label: "Fixed (points)" }],
  profit_lock_modes: [{ id: "POINTS", label: "Fixed (points)" }, { id: "PERCENT", label: "Percent" }],
};

export function ConfigureDialog({ strategy, open, onOpenChange, onSave }: Props) {
  const { data: catalog } = useBuilderCatalog();
  const [state, setState] = useState<RuleSectionsState>(() =>
    stateFromConfig({
      config: strategy.config as Record<string, unknown>,
      timeframe: strategy.timeframe,
      capital: strategy.capital,
      mode: strategy.mode,
    })
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-3xl">
        <DialogHeader>
          <DialogTitle>Configure “{strategy.name}”</DialogTitle>
          <DialogDescription>
            Full rule set with per-parameter timeframe, basis and rounding. Stop the strategy before changing.
          </DialogDescription>
        </DialogHeader>

        <StrategyRuleSections state={state} onChange={setState} catalog={catalog ?? FALLBACK} />

        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button onClick={() => onSave(stateToPayload(state))}>Save configuration</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
