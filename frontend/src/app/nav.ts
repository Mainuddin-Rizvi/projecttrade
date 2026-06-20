import {
  LayoutDashboard,
  LineChart,
  Search,
  ScrollText,
  Users,
  ShieldAlert,
  Send,
  FlaskConical,
  ClipboardCheck,
  PlaneTakeoff,
  ListTree,
  CalendarClock,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  label: string;
  to: string;
  icon: LucideIcon;
  /** Phase in which this screen becomes fully functional (for the roadmap badge). */
  phase: number;
  group: "Trading" | "Markets" | "Automation" | "System";
}

/** Sidebar navigation — replaces the legacy single scrolling page. */
export const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", to: "/", icon: LayoutDashboard, phase: 1, group: "Trading" },
  { label: "Strategies", to: "/strategies", icon: LineChart, phase: 1, group: "Trading" },
  { label: "Instruments", to: "/instruments", icon: Search, phase: 1, group: "Trading" },
  { label: "Trade Log", to: "/trades", icon: ScrollText, phase: 1, group: "Trading" },
  { label: "Brokers & Users", to: "/brokers", icon: Users, phase: 1, group: "System" },
  { label: "Risk", to: "/risk", icon: ShieldAlert, phase: 1, group: "System" },
  { label: "Scheduler", to: "/scheduler", icon: CalendarClock, phase: 1, group: "Automation" },
  { label: "Telegram Bridge", to: "/telegram", icon: Send, phase: 3, group: "Automation" },
  { label: "Backtest", to: "/backtest", icon: FlaskConical, phase: 4, group: "Markets" },
  { label: "Audit & Reports", to: "/audit", icon: ClipboardCheck, phase: 4, group: "Markets" },
  { label: "Symbols", to: "/symbols", icon: ListTree, phase: 2, group: "Markets" },
  { label: "Mini-Trader", to: "/mini-trader", icon: PlaneTakeoff, phase: 5, group: "Automation" },
];

export const NAV_GROUPS: NavItem["group"][] = ["Trading", "Markets", "Automation", "System"];
