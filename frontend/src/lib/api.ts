import axios from "axios";

// Base URL is injected at build time via Vite env. Falls back to same-origin /api
// (useful when the frontend is served behind a reverse proxy with the backend).
const baseURL = import.meta.env.VITE_API_BASE_URL || "/api";

export const api = axios.create({
  baseURL,
  headers: { "Content-Type": "application/json" },
  timeout: 30000,
});

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  environment: string;
  database: { connected: boolean; error: string };
}

export interface PublicConfig {
  app_name: string;
  version: string;
  capital_ladder: number[];
  default_capital: number;
  market_open_time: string;
  market_close_time: string;
  supported_brokers: string[];
}

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await api.get<HealthResponse>("/health");
  return data;
}

export async function fetchPublicConfig(): Promise<PublicConfig> {
  const { data } = await api.get<PublicConfig>("/config/public");
  return data;
}
