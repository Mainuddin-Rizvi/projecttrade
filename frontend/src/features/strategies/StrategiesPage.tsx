import { useEffect, useMemo, useRef, useState } from "react";
import { Play, Square, Settings2, Trash2, Rocket, Wand2 } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatINR, capitalLabel, cn } from "@/lib/utils";
import {
  useStrategies,
  useStrategyMetrics,
  useTemplateMetrics,
  useStrategyActions,
} from "@/lib/queries";
import type { Strategy } from "@/lib/types";
import { DeployDialog } from "./DeployDialog";
import { ConfigurePanel } from "./ConfigurePanel";
import { BuilderPanel } from "./BuilderPanel";

// Inline editor opened below the tables (no modal): build a new strategy or configure
// an existing deployment.
type Editor = { kind: "build" } | { kind: "configure"; strategy: Strategy } | null;

function Pnl({ value }: { value: number | null | undefined }) {
  if (value === null || value === undefined) return <span className="text-muted-foreground">—</span>;
  return (
    <span className={cn("tabular", value > 0 ? "text-success" : value < 0 ? "text-destructive" : "")}>
      {formatINR(value)}
    </span>
  );
}

export default function StrategiesPage() {
  const { data: strategies = [], isLoading } = useStrategies();
  const { data: templateMetrics = [] } = useTemplateMetrics();
  const { data: deploymentMetrics = [] } = useStrategyMetrics();
  const actions = useStrategyActions();

  const [deployFrom, setDeployFrom] = useState<Strategy | null>(null);
  const [editor, setEditor] = useState<Editor>(null);
  const editorRef = useRef<HTMLDivElement>(null);

  // Smoothly scroll the inline editor into view whenever it opens/changes.
  useEffect(() => {
    if (editor) editorRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [editor]);

  const templates = useMemo(() => strategies.filter((s) => s.is_template), [strategies]);
  const deployments = useMemo(() => strategies.filter((s) => !s.is_template), [strategies]);
  const tmById = useMemo(() => Object.fromEntries(templateMetrics.map((m) => [m.strategy_id, m])), [templateMetrics]);
  const depById = useMemo(
    () => Object.fromEntries(deploymentMetrics.map((m) => [m.strategy_id, m])),
    [deploymentMetrics]
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Strategies"
        description="Reusable strategy templates and their deployed instruments."
        actions={
          <Button onClick={() => setEditor(editor?.kind === "build" ? null : { kind: "build" })}>
            <Wand2 className="h-4 w-4" /> {editor?.kind === "build" ? "Close Builder" : "Build Strategy"}
          </Button>
        }
      />

      {/* Templates */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">🧠 Reusable Strategy Templates</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Strategy</TableHead>
                <TableHead>Type</TableHead>
                <TableHead className="text-right">Capital</TableHead>
                <TableHead className="text-right">Cumulative P&L</TableHead>
                <TableHead className="text-right">Trades</TableHead>
                <TableHead className="text-right">Today P&L</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {templates.map((t) => {
                const m = tmById[t.id];
                return (
                  <TableRow key={t.id}>
                    <TableCell className="font-medium" title={`Created ${new Date(t.created_at).toLocaleString()}`}>
                      {t.name}
                    </TableCell>
                    <TableCell className="text-muted-foreground text-xs">{t.strategy_type}</TableCell>
                    <TableCell className="text-right tabular">₹{capitalLabel(t.capital)}</TableCell>
                    <TableCell className="text-right"><Pnl value={m?.cumulative_pnl} /></TableCell>
                    <TableCell className="text-right tabular">{m?.cumulative_trades ?? 0}</TableCell>
                    <TableCell className="text-right"><Pnl value={m?.today_pnl} /></TableCell>
                    <TableCell className="text-right">
                      <Button size="sm" variant="outline" onClick={() => setDeployFrom(t)}>
                        <Rocket className="h-3.5 w-3.5" /> Deploy
                      </Button>
                    </TableCell>
                  </TableRow>
                );
              })}
              {templates.length === 0 && !isLoading && (
                <TableRow>
                  <TableCell colSpan={7} className="py-8 text-center text-muted-foreground">
                    No reusable templates.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Deployments */}
      <Card>
        <CardHeader>
          <CardTitle>Algo Strategy — Deployments</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Strategy</TableHead>
                <TableHead>Instrument</TableHead>
                <TableHead className="text-right">Capital</TableHead>
                <TableHead>Mode</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Today</TableHead>
                <TableHead className="text-right">Cumulative</TableHead>
                <TableHead className="text-right">Controls</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {deployments.map((s) => {
                const m = depById[s.id];
                const running = s.status === "RUNNING";
                return (
                  <TableRow key={s.id}>
                    <TableCell className="font-medium" title={`Created ${new Date(s.created_at).toLocaleString()}`}>
                      {s.name}
                    </TableCell>
                    <TableCell className="tabular text-xs">
                      {s.symbol || <span className="text-muted-foreground">unassigned</span>}
                      <div className="text-[11px] text-muted-foreground">{s.timeframe}</div>
                    </TableCell>
                    <TableCell className="text-right tabular">₹{capitalLabel(s.capital)}</TableCell>
                    <TableCell>
                      <button
                        className="text-xs"
                        title="Toggle Paper/Live (stop strategy first)"
                        onClick={() =>
                          !running && actions.setMode.mutate({ id: s.id, mode: s.mode === "LIVE" ? "PAPER" : "LIVE" })
                        }
                      >
                        <Badge variant={s.mode === "LIVE" ? "destructive" : "secondary"}>
                          {s.mode === "LIVE" ? "Live" : "Paper"}
                        </Badge>
                      </button>
                    </TableCell>
                    <TableCell>
                      <Badge variant={running ? "success" : "muted"}>{s.status}</Badge>
                    </TableCell>
                    <TableCell className="text-right"><Pnl value={m?.today_pnl} /></TableCell>
                    <TableCell className="text-right"><Pnl value={m?.cumulative_pnl} /></TableCell>
                    <TableCell>
                      <div className="flex items-center justify-end gap-1">
                        {running ? (
                          <Button size="icon" variant="ghost" title="Stop" onClick={() => actions.stop.mutate(s.id)}>
                            <Square className="h-4 w-4 text-destructive" />
                          </Button>
                        ) : (
                          <Button size="icon" variant="ghost" title="Start" onClick={() => actions.start.mutate(s.id)}>
                            <Play className="h-4 w-4 text-success" />
                          </Button>
                        )}
                        <Button
                          size="icon"
                          variant={editor?.kind === "configure" && editor.strategy.id === s.id ? "secondary" : "ghost"}
                          title="Configure"
                          onClick={() =>
                            setEditor(
                              editor?.kind === "configure" && editor.strategy.id === s.id
                                ? null
                                : { kind: "configure", strategy: s }
                            )
                          }
                        >
                          <Settings2 className="h-4 w-4" />
                        </Button>
                        <Button
                          size="icon"
                          variant="ghost"
                          title="Delete"
                          disabled={running}
                          onClick={() => actions.remove.mutate(s.id)}
                        >
                          <Trash2 className="h-4 w-4 text-destructive" />
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                );
              })}
              {deployments.length === 0 && !isLoading && (
                <TableRow>
                  <TableCell colSpan={8} className="py-8 text-center text-muted-foreground">
                    No deployments yet. Deploy a template to an instrument above.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Inline editor (opens on the same page, below the tables) */}
      {editor && (
        <div ref={editorRef} className="scroll-mt-4">
          {editor.kind === "build" ? (
            <BuilderPanel
              onClose={() => setEditor(null)}
              onCreate={(body) => actions.build.mutate(body, { onSuccess: () => setEditor(null) })}
            />
          ) : (
            <ConfigurePanel
              key={editor.strategy.id}
              strategy={editor.strategy}
              onClose={() => setEditor(null)}
              onSave={(body) =>
                actions.updateAdvancedConfig.mutate(
                  { id: editor.strategy.id, body },
                  { onSuccess: () => setEditor(null) }
                )
              }
            />
          )}
        </div>
      )}

      {/* Deploy stays a quick modal (small, single-purpose) */}
      {deployFrom && (
        <DeployDialog
          template={deployFrom}
          open={!!deployFrom}
          onOpenChange={(o) => !o && setDeployFrom(null)}
          onDeploy={(body) =>
            actions.clone.mutate({ id: deployFrom.id, body }, { onSuccess: () => setDeployFrom(null) })
          }
        />
      )}
    </div>
  );
}
