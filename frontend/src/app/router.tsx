import { createBrowserRouter } from "react-router-dom";
import AppShell from "./AppShell";
import DashboardPage from "@/features/dashboard/DashboardPage";
import StrategiesPage from "@/features/strategies/StrategiesPage";
import InstrumentsPage from "@/features/instruments/InstrumentsPage";
import TradesPage from "@/features/trades/TradesPage";
import BrokersPage from "@/features/brokers/BrokersPage";
import RiskPage from "@/features/risk/RiskPage";
import SchedulerPage from "@/features/scheduler/SchedulerPage";
import SymbolsPage from "@/features/symbols/SymbolsPage";
import TelegramPage from "@/features/telegram/TelegramPage";
import { PlaceholderPage } from "@/features/PlaceholderPage";

// Phase 1+ pages replace these placeholders as each slice lands. The placeholder
// content documents exactly what each screen will contain.
export const router = createBrowserRouter([
  {
    path: "/",
    element: <AppShell />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: "strategies", element: <StrategiesPage /> },
      { path: "instruments", element: <InstrumentsPage /> },
      { path: "trades", element: <TradesPage /> },
      { path: "brokers", element: <BrokersPage /> },
      { path: "risk", element: <RiskPage /> },
      { path: "scheduler", element: <SchedulerPage /> },
      { path: "telegram", element: <TelegramPage /> },
      {
        path: "backtest",
        element: (
          <PlaceholderPage
            title="Backtest"
            description="FYERS historical backtests with configurable overrides."
            phase={4}
            features={[
              "Search symbol, pick strategy template, date range",
              "FYERS 5-second candles for recent ranges",
              "Results: trades, win rate, P&L, drawdown, profit factor + CSV",
            ]}
          />
        ),
      },
      {
        path: "audit",
        element: (
          <PlaceholderPage
            title="Audit & Reports"
            description="P&L reconciliation across strategy / symbol / trade level."
            phase={4}
            features={[
              "Strategy-wise, symbol-wise, combined and trade-level views",
              "Stored vs recalculated P&L difference",
              "xlsx / csv export",
            ]}
          />
        ),
      },
      { path: "symbols", element: <SymbolsPage /> },
      {
        path: "mini-trader",
        element: (
          <PlaceholderPage
            title="Mini-Trader"
            description="Floating command + live-trade overlay."
            phase={5}
            features={[
              "Draggable floating panel, state cycle (icon → compact → full)",
              "Command input with history; live-trade row",
              "Quick actions: CSL (SL at cost), BFP (book 50%), EA (exit all)",
            ]}
          />
        ),
      },
      {
        path: "*",
        element: (
          <PlaceholderPage
            title="Not found"
            description="This route does not exist."
            phase={0}
            features={["Use the sidebar to navigate."]}
          />
        ),
      },
    ],
  },
]);
