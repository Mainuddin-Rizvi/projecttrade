import { describe, expect, it } from "vitest";
import { NAV_ITEMS, NAV_GROUPS } from "@/app/nav";

describe("sidebar navigation", () => {
  it("exposes a route for every legacy feature area", () => {
    const labels = NAV_ITEMS.map((i) => i.label);
    for (const expected of [
      "Dashboard",
      "Strategies",
      "Instruments",
      "Trade Log",
      "Brokers & Users",
      "Risk",
      "Scheduler",
      "Telegram Bridge",
      "Backtest",
      "Audit & Reports",
      "Symbols",
      "Mini-Trader",
    ]) {
      expect(labels).toContain(expected);
    }
  });

  it("assigns every nav item to a known group", () => {
    for (const item of NAV_ITEMS) {
      expect(NAV_GROUPS).toContain(item.group);
    }
  });

  it("has a unique route per item", () => {
    const routes = NAV_ITEMS.map((i) => i.to);
    expect(new Set(routes).size).toBe(routes.length);
  });
});
