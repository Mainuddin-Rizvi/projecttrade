import { useState } from "react";
import { X } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { useBuilderCatalog } from "@/lib/queries";
import type { Strategy } from "@/lib/types";
import { StrategyRuleSections, stateFromConfig, stateToPayload, type RuleSectionsState } from "./StrategyForm";

interface Props {
  strategy: Strategy;
  onClose: () => void;
  onSave: (body: Record<string, unknown>) => void;
}

const FALLBACK = {
  stop_loss_modes: [{ id: "PERCENT", label: "Percent" }, { id: "POINTS", label: "Fixed (points)" }],
  trailing_modes: [{ id: "PERCENT", label: "Percent" }, { id: "POINTS", label: "Fixed (points)" }],
  target_modes: [{ id: "PERCENT", label: "Percent" }, { id: "POINTS", label: "Fixed (points)" }],
  profit_lock_modes: [{ id: "POINTS", label: "Fixed (points)" }, { id: "PERCENT", label: "Percent" }],
};

export function ConfigurePanel({ strategy, onClose, onSave }: Props) {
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
    <Card className="border-primary/40 ring-1 ring-primary/20">
      <CardHeader className="flex flex-row items-center justify-between border-b">
        <div>
          <CardTitle>Configure “{strategy.name}”</CardTitle>
          <p className="text-xs text-muted-foreground">
            {strategy.symbol || "no instrument"} · stop the strategy before saving changes
          </p>
        </div>
        <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close">
          <X className="h-4 w-4" />
        </Button>
      </CardHeader>
      <CardContent className="space-y-4 pt-5">
        <StrategyRuleSections state={state} onChange={setState} catalog={catalog ?? FALLBACK} />
        <div className="flex justify-end gap-2 border-t pt-4">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={() => onSave(stateToPayload(state))}>Save configuration</Button>
        </div>
      </CardContent>
    </Card>
  );
}
