import { Plane } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export default function MiniTraderPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Mini-Trader"
        description="A floating command + live-trade overlay, available on every screen."
        actions={<Badge variant="success">Active (bottom-right)</Badge>}
      />

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Plane className="h-5 w-5 -rotate-45 text-primary" /> How to use it
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <p className="text-muted-foreground">
            The Mini-Trader floats over the dashboard (look bottom-right for the airplane
            icon). It is draggable, remembers its last position, and stays inside the screen.
          </p>
          <ul className="grid gap-2">
            {[
              ["Shift + Z", "Cycle states: minimized icon → compact command → full view"],
              ["Click the icon", "Open the compact command view"],
              ["Type + Enter", "Parse & log a command (e.g. “Buy CE 23500 at CMP SL 48 Target 55/56”)"],
              ["↑ / ↓ in the box", "Step through your recent command history"],
              ["CSL", "Send “Shift SL at cost”"],
              ["BFP", "Send “Book Profit 50%”"],
              ["EA", "Exit all (quick exit)"],
            ].map(([k, v]) => (
              <li key={k} className="flex items-start gap-3">
                <kbd className="rounded border bg-muted px-2 py-0.5 text-xs font-medium">{k}</kbd>
                <span className="text-muted-foreground">{v}</span>
              </li>
            ))}
          </ul>
          <p className="text-xs text-muted-foreground">
            Commands go through the same parser as the Telegram bridge (paper-safe; they
            are parsed and logged). A true always-on-top overlay across other applications
            (e.g. over a broker chart window) would require the optional Tauri/Electron
            desktop shell — see the migration notes.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
