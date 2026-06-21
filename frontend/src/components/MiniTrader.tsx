import { useCallback, useEffect, useRef, useState } from "react";
import { Plane, ArrowUp, ArrowDown, Send, X } from "lucide-react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { api } from "@/lib/api";

/**
 * Floating Mini-Trader overlay.
 *
 * In-app implementation of the legacy floating command window: draggable, remembers
 * its position, stays in screen bounds, and cycles through three states on tap or the
 * global Shift+Z hotkey: minimized airplane icon -> compact command view -> full view
 * with the live-trade row and quick actions (CSL / BFP / EA).
 *
 * (A true always-on-top OS overlay across other apps would require a Tauri/Electron
 * desktop shell; this panel covers the in-dashboard use case fully.)
 */
type PanelState = 0 | 1 | 2; // 0 minimized, 1 compact, 2 full

const POS_KEY = "sma-mini-trader-pos";
const VIS_KEY = "sma-mini-trader-visible";

export function MiniTrader() {
  const [visible, setVisible] = useState(() => localStorage.getItem(VIS_KEY) !== "false");
  const [state, setState] = useState<PanelState>(0);
  const [pos, setPos] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem(POS_KEY) || "") as { x: number; y: number };
    } catch {
      return { x: window.innerWidth - 280, y: window.innerHeight - 160 };
    }
  });
  const [message, setMessage] = useState("");
  const [history, setHistory] = useState<string[]>([]);
  const [histIndex, setHistIndex] = useState(-1);
  const [lastResult, setLastResult] = useState<string>("");
  const dragRef = useRef<{ dx: number; dy: number } | null>(null);

  const clamp = useCallback((x: number, y: number) => {
    const w = state === 0 ? 56 : 264;
    const h = state === 0 ? 56 : state === 1 ? 120 : 220;
    return {
      x: Math.max(8, Math.min(x, window.innerWidth - w - 8)),
      y: Math.max(8, Math.min(y, window.innerHeight - h - 8)),
    };
  }, [state]);

  useEffect(() => {
    localStorage.setItem(POS_KEY, JSON.stringify(pos));
  }, [pos]);
  useEffect(() => {
    localStorage.setItem(VIS_KEY, String(visible));
  }, [visible]);

  // Shift+Z cycles state globally.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.shiftKey && (e.key === "Z" || e.key === "z")) {
        const tag = (e.target as HTMLElement)?.tagName;
        if (tag === "INPUT" || tag === "TEXTAREA") return;
        e.preventDefault();
        setVisible(true);
        setState((s) => ((s + 1) % 3) as PanelState);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const onPointerDown = (e: React.PointerEvent) => {
    dragRef.current = { dx: e.clientX - pos.x, dy: e.clientY - pos.y };
    (e.target as HTMLElement).setPointerCapture(e.pointerId);
  };
  const onPointerMove = (e: React.PointerEvent) => {
    if (!dragRef.current) return;
    setPos(clamp(e.clientX - dragRef.current.dx, e.clientY - dragRef.current.dy));
  };
  const onPointerUp = () => {
    dragRef.current = null;
  };

  const send = async (text: string, okMsg = "Command parsed") => {
    if (!text.trim()) return;
    try {
      const res = await api.post("/telegram/test-command", { text });
      const action = (res.data as { parsed: { action: string } }).parsed.action;
      setLastResult(`${text} → ${action}`);
      setHistory((h) => [text, ...h].slice(0, 50));
      setHistIndex(-1);
      setMessage("");
      toast.success(`${okMsg}: ${action}`);
    } catch {
      toast.error("Command failed");
    }
  };

  const quickExit = async () => {
    try {
      await api.post("/telegram/quick-exit");
      setLastResult("Exit all → EXIT");
      toast.success("Exit-all recorded");
    } catch {
      toast.error("Quick exit failed");
    }
  };

  const onInputKey = (e: React.KeyboardEvent) => {
    if (e.key === "Enter") send(message);
    else if (e.key === "ArrowUp") {
      e.preventDefault();
      const next = Math.min(histIndex + 1, history.length - 1);
      if (history[next] !== undefined) {
        setHistIndex(next);
        setMessage(history[next]);
      }
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      const next = histIndex - 1;
      setHistIndex(next);
      setMessage(next >= 0 ? history[next] : "");
    }
  };

  if (!visible) return null;

  return (
    <div
      className="fixed z-[60] select-none"
      style={{ left: pos.x, top: pos.y }}
    >
      {state === 0 ? (
        <button
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onClick={() => setState(1)}
          title="Mini-Trader (Shift+Z)"
          className="flex h-14 w-14 items-center justify-center rounded-full bg-primary text-primary-foreground shadow-lg ring-2 ring-background hover:scale-105 transition"
        >
          <Plane className="h-6 w-6 -rotate-45" />
        </button>
      ) : (
        <div className="w-64 rounded-lg border bg-card shadow-2xl">
          <div
            className="flex cursor-move items-center justify-between rounded-t-lg bg-primary px-3 py-2 text-primary-foreground"
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={onPointerUp}
          >
            <span className="flex items-center gap-1.5 text-xs font-semibold">
              <Plane className="h-3.5 w-3.5 -rotate-45" /> Mini-Trader
            </span>
            <div className="flex items-center gap-1">
              <button onClick={() => setState((s) => ((s + 1) % 3) as PanelState)} className="text-xs opacity-80 hover:opacity-100" title="Cycle (Shift+Z)">⤢</button>
              <button onClick={() => setVisible(false)} title="Hide"><X className="h-3.5 w-3.5" /></button>
            </div>
          </div>

          <div className="space-y-2 p-3">
            <div className="flex gap-1">
              <input
                className="h-8 flex-1 rounded-md border border-input bg-background px-2 text-xs focus:outline-none focus:ring-1 focus:ring-ring"
                placeholder="PE 23200 near 81 SL 78…"
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                onKeyDown={onInputKey}
              />
              <button onClick={() => send(message)} className="flex h-8 w-8 items-center justify-center rounded-md bg-primary text-primary-foreground">
                <Send className="h-3.5 w-3.5" />
              </button>
            </div>
            {lastResult && <div className="truncate text-[11px] text-muted-foreground" title={lastResult}>{lastResult}</div>}

            {state === 2 && (
              <>
                <div className="rounded-md border p-2 text-[11px]">
                  <div className="flex justify-between"><span className="text-muted-foreground">Last command history</span></div>
                  <div className="mt-1 max-h-16 overflow-auto">
                    {history.length === 0 ? (
                      <span className="text-muted-foreground">none yet</span>
                    ) : (
                      history.slice(0, 5).map((h, i) => <div key={i} className="truncate">{h}</div>)
                    )}
                  </div>
                </div>
                <div className="grid grid-cols-3 gap-1">
                  <button onClick={() => send("Shift SL at cost", "SL at cost")} className="rounded-md bg-secondary py-1.5 text-[11px] font-medium hover:bg-secondary/80" title="SL at cost">CSL</button>
                  <button onClick={() => send("Book Profit 50%", "Book 50%")} className="rounded-md bg-secondary py-1.5 text-[11px] font-medium hover:bg-secondary/80" title="Book 50% profit">BFP</button>
                  <button onClick={quickExit} className="rounded-md bg-destructive py-1.5 text-[11px] font-medium text-destructive-foreground hover:bg-destructive/90" title="Exit all">EA</button>
                </div>
              </>
            )}
            <div className="flex items-center justify-between text-[10px] text-muted-foreground">
              <span>Shift+Z to cycle</span>
              <span>{["min", "compact", "full"][state]}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
