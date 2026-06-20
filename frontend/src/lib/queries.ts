import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "./api";
import type {
  AccountMetric,
  Broker,
  RiskState,
  SchedulerState,
  Strategy,
  StrategyMetric,
  Summary,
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
