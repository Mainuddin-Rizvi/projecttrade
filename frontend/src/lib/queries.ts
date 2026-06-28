import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "./api";
import type {
  AccountMetric,
  AuditSummary,
  BacktestResult,
  Broker,
  FyersStatus,
  RiskState,
  SchedulerState,
  Strategy,
  StrategyMetric,
  Summary,
  SymbolRecord,
  TelegramLog,
  TelegramStatus,
  TemplateMetric,
  Trade,
} from "./types";

const get = async <T>(url: string): Promise<T> => (await api.get<T>(url)).data;

// ---- Queries ----
export const useSummary = () =>
  useQuery({ queryKey: ["summary"], queryFn: () => get<Summary>("/summary"), refetchInterval: 15000 });

export const useStrategies = () =>
  useQuery({ queryKey: ["strategies"], queryFn: () => get<Strategy[]>("/strategies") });

export const useTemplateMetrics = () =>
  useQuery({ queryKey: ["template-metrics"], queryFn: () => get<TemplateMetric[]>("/strategy-template-metrics") });

export const useStrategyMetrics = () =>
  useQuery({ queryKey: ["strategy-metrics"], queryFn: () => get<StrategyMetric[]>("/strategy-metrics") });

export const useTrades = () =>
  useQuery({ queryKey: ["trades"], queryFn: () => get<Trade[]>("/trades") });

export const useRisk = () =>
  useQuery({ queryKey: ["risk"], queryFn: () => get<RiskState>("/risk") });

export const useScheduler = () =>
  useQuery({ queryKey: ["scheduler"], queryFn: () => get<SchedulerState>("/scheduler") });

export const useAccountMetrics = () =>
  useQuery({ queryKey: ["account-metrics"], queryFn: () => get<AccountMetric[]>("/account-metrics") });

export const useBrokers = () =>
  useQuery({ queryKey: ["brokers"], queryFn: () => get<Broker[]>("/brokers") });

export interface ModeOption {
  id: string;
  label: string;
}

export interface BuilderCatalog {
  indicators: Array<{ id: string; label: string; fields: string[]; defaults: Record<string, number> }>;
  candle_fields: string[];
  operators: string[];
  timeframes: string[];
  timeframe_units: string[];
  value_basis: string[];
  exchanges: string[];
  execution_modes: string[];
  condition_sources: string[];
  condition_logic: string[];
  stop_loss_modes: ModeOption[];
  trailing_modes: ModeOption[];
  target_modes: ModeOption[];
  profit_lock_modes: ModeOption[];
}

export const useBuilderCatalog = () =>
  useQuery({ queryKey: ["builder-catalog"], queryFn: () => get<BuilderCatalog>("/strategy-builder/catalog"), staleTime: 600000 });

export const useFyersStatus = () =>
  useQuery({ queryKey: ["fyers-status"], queryFn: () => get<FyersStatus>("/fyers/status"), refetchInterval: 20000 });

export const useFyersAccounts = () =>
  useQuery({
    queryKey: ["fyers-accounts"],
    queryFn: () => get<import("./types").FyersAccountStatus[]>("/fyers/accounts"),
    refetchInterval: 20000,
  });

export function useAccountActions() {
  const qc = useQueryClient();
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["account-metrics"] });
    qc.invalidateQueries({ queryKey: ["fyers-accounts"] });
    qc.invalidateQueries({ queryKey: ["brokers"] });
    qc.invalidateQueries({ queryKey: ["strategies"] });
  };
  return {
    create: useMutation({
      mutationFn: (body: Record<string, unknown>) => api.post("/accounts", body),
      onSuccess: () => { refresh(); toast.success("Account added"); },
      onError: (e) => toast.error(errMessage(e)),
    }),
    updateCredentials: useMutation({
      mutationFn: ({ id, body }: { id: string; body: Record<string, unknown> }) =>
        api.patch(`/accounts/${id}/credentials`, body),
      onSuccess: () => { refresh(); toast.success("Credentials updated — reconnect FYERS"); },
      onError: (e) => toast.error(errMessage(e)),
    }),
    updateProfile: useMutation({
      mutationFn: ({ id, body }: { id: string; body: Record<string, unknown> }) =>
        api.patch(`/accounts/${id}/profile`, body),
      onSuccess: () => { refresh(); toast.success("Account updated"); },
      onError: (e) => toast.error(errMessage(e)),
    }),
    assignStrategy: useMutation({
      mutationFn: ({ id, strategyId }: { id: string; strategyId: string }) =>
        api.post(`/accounts/${id}/strategies`, { strategy_id: strategyId }),
      onSuccess: () => { refresh(); toast.success("Strategy assigned"); },
      onError: (e) => toast.error(errMessage(e)),
    }),
    remove: useMutation({
      mutationFn: (id: string) => api.delete(`/accounts/${id}`),
      onSuccess: () => { refresh(); toast.success("Account removed"); },
      onError: (e) => toast.error(errMessage(e)),
    }),
  };
}

export const useSymbolStatus = () =>
  useQuery({ queryKey: ["symbol-status"], queryFn: () => get<{ files: Record<string, { exists: boolean; size: number }> }>("/symbols/status") });

export function useSymbolSearch(query: string, assetType = "ALL", exchange = "ALL") {
  return useQuery({
    queryKey: ["symbol-search", query, assetType, exchange],
    queryFn: () =>
      get<SymbolRecord[]>(
        `/symbols/search?q=${encodeURIComponent(query)}&limit=20&asset_type=${assetType}&exchange=${exchange}`
      ),
    enabled: query.trim().length >= 2,
  });
}

export const useAudit = (level: string) =>
  useQuery({ queryKey: ["audit", level], queryFn: () => get<AuditSummary>(`/audit/summary?level=${level}`) });

export function useBacktestRun() {
  return useMutation({
    mutationFn: (body: { strategy_id: string; symbol?: string; date_from: string; date_to: string; capital?: number; config_overrides?: Record<string, unknown> }) =>
      api.post<BacktestResult>("/backtests", body).then((r) => r.data),
    onError: (e) => toast.error(errMessage(e)),
  });
}

export const useTelegramStatus = () =>
  useQuery({ queryKey: ["telegram-status"], queryFn: () => get<TelegramStatus>("/telegram/status"), refetchInterval: 20000 });

export const useTelegramHistory = (limit = 200) =>
  useQuery({ queryKey: ["telegram-history", limit], queryFn: () => get<TelegramLog[]>(`/telegram/history?limit=${limit}`) });

export function useTelegramActions() {
  const qc = useQueryClient();
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["telegram-status"] });
    qc.invalidateQueries({ queryKey: ["telegram-history"] });
  };
  return {
    updateConfig: useMutation({
      mutationFn: (body: Partial<TelegramStatus>) => api.put("/telegram/config", body),
      onSuccess: () => { refresh(); toast.success("Telegram setup saved"); },
      onError: (e) => toast.error(errMessage(e)),
    }),
    testCommand: useMutation({
      mutationFn: (text: string) => api.post("/telegram/test-command", { text }),
      onSuccess: () => refresh(),
      onError: (e) => toast.error(errMessage(e)),
    }),
    clearLogs: useMutation({
      mutationFn: () => api.delete("/telegram/logs"),
      onSuccess: () => { refresh(); toast.success("Log cleared"); },
      onError: (e) => toast.error(errMessage(e)),
    }),
  };
}

export function useSymbolActions() {
  const qc = useQueryClient();
  return {
    refreshMaster: useMutation({
      mutationFn: () => api.post("/symbols/refresh"),
      onSuccess: () => {
        qc.invalidateQueries({ queryKey: ["symbol-status"] });
        toast.success("Symbol master refreshed");
      },
      onError: (e) => toast.error(errMessage(e)),
    }),
    reconnectFyers: useMutation({
      mutationFn: () => api.post("/fyers/reconnect-feed"),
      onSuccess: () => {
        qc.invalidateQueries({ queryKey: ["fyers-status"] });
        toast.success("FYERS feed reconnecting");
      },
      onError: (e) => toast.error(errMessage(e)),
    }),
  };
}

// ---- Mutations ----
function useInvalidate() {
  const qc = useQueryClient();
  return () =>
    ["strategies", "template-metrics", "strategy-metrics", "summary", "trades"].forEach((k) =>
      qc.invalidateQueries({ queryKey: [k] })
    );
}

function errMessage(e: unknown): string {
  const anyE = e as { response?: { data?: { detail?: string } }; message?: string };
  return anyE.response?.data?.detail || anyE.message || "Request failed";
}

export function useStrategyActions() {
  const invalidate = useInvalidate();
  const qc = useQueryClient();

  const make = <V>(fn: (v: V) => Promise<unknown>, ok: string) =>
    useMutation({
      mutationFn: fn,
      onSuccess: () => {
        invalidate();
        toast.success(ok);
      },
      onError: (e) => toast.error(errMessage(e)),
    });

  return {
    start: make<string>((id) => api.post(`/strategies/${id}/start`), "Strategy started"),
    stop: make<string>((id) => api.post(`/strategies/${id}/stop`), "Strategy stopped"),
    rename: make<{ id: string; name: string }>(
      ({ id, name }) => api.patch(`/strategies/${id}/name`, { name }),
      "Renamed"
    ),
    setCapital: make<{ id: string; capital: number }>(
      ({ id, capital }) => api.patch(`/strategies/${id}/capital`, { capital }),
      "Capital updated"
    ),
    setMode: make<{ id: string; mode: "PAPER" | "LIVE" }>(
      ({ id, mode }) => api.patch(`/strategies/${id}/mode`, { mode }),
      "Mode updated"
    ),
    clone: make<{ id: string; body: Record<string, unknown> }>(
      ({ id, body }) => api.post(`/strategies/${id}/clone`, body),
      "Deployed to instrument"
    ),
    updateConfig: make<{ id: string; body: Record<string, unknown> }>(
      ({ id, body }) => api.patch(`/strategies/${id}/config`, body),
      "Configuration saved"
    ),
    updateAdvancedConfig: make<{ id: string; body: Record<string, unknown> }>(
      ({ id, body }) => api.patch(`/strategies/${id}/advanced-config`, body),
      "Configuration saved"
    ),
    build: make<Record<string, unknown>>(
      (body) => api.post("/strategy-builder", body),
      "Strategy created"
    ),
    remove: useMutation({
      mutationFn: (id: string) => api.delete<{ undo_token: string }>(`/strategies/${id}`),
      onSuccess: (res) => {
        invalidate();
        const token = (res.data as { undo_token?: string }).undo_token;
        toast.success("Strategy deleted", {
          action: token
            ? {
                label: "Undo",
                onClick: async () => {
                  await api.post(`/strategies/undo-delete/${token}`);
                  invalidate();
                  toast.success("Restored");
                },
              }
            : undefined,
        });
      },
      onError: (e) => toast.error(errMessage(e)),
    }),
    invalidateAll: () => qc.invalidateQueries(),
  };
}

export function useRiskActions() {
  const qc = useQueryClient();
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["risk"] });
    qc.invalidateQueries({ queryKey: ["summary"] });
  };
  return {
    setKillSwitch: useMutation({
      mutationFn: (enabled: boolean) => api.post(`/risk/kill-switch?enabled=${enabled}`),
      onSuccess: () => {
        refresh();
        toast.success("Kill switch updated");
      },
      onError: (e) => toast.error(errMessage(e)),
    }),
    updateLimits: useMutation({
      mutationFn: (body: Partial<RiskState>) => api.patch("/risk", body),
      onSuccess: () => {
        refresh();
        toast.success("Risk limits saved");
      },
      onError: (e) => toast.error(errMessage(e)),
    }),
  };
}

export function useSchedulerActions() {
  const qc = useQueryClient();
  return {
    update: useMutation({
      mutationFn: (body: Partial<SchedulerState>) => api.patch("/scheduler", body),
      onSuccess: () => {
        qc.invalidateQueries({ queryKey: ["scheduler"] });
        toast.success("Scheduler saved");
      },
      onError: (e) => toast.error(errMessage(e)),
    }),
  };
}
