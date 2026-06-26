export type ExecutionMode = "OFF" | "DRY_RUN" | "PAPER" | "LIVE";
export type StrategyStatus = "STOPPED" | "RUNNING" | "PAUSED";

export interface Strategy {
  id: string;
  user_id: string;
  name: string;
  strategy_type: string;
  broker_account_id: string;
  symbol: string;
  timeframe: string;
  mode: ExecutionMode;
  status: StrategyStatus;
  capital: number;
  config: Record<string, unknown>;
  is_template: boolean;
  template_id: string | null;
  created_at: string;
}

export interface TemplateMetric {
  strategy_id: string;
  capital: number;
  cumulative_pnl: number;
  cumulative_pnl_percent: number;
  cumulative_trades: number;
  today_pnl: number;
  today_pnl_percent: number;
  today_trades: number;
  live_pnl: number;
}

export interface StrategyMetric {
  strategy_id: string;
  strategy_name: string;
  symbol: string;
  status: StrategyStatus;
  today_trades: number;
  today_pnl: number;
  cumulative_trades: number;
  cumulative_pnl: number;
  open_positions: number;
  current_trade_pnl: number | null;
}

export interface Trade {
  id: string;
  user_id: string;
  strategy_id: string;
  symbol: string;
  entry_time: string;
  exit_time: string;
  entry_price: number;
  exit_price: number;
  qty: number;
  pnl: number;
  mode: ExecutionMode;
  gross_pnl: number | null;
  charges: number;
  exit_reason: string;
}

export interface Summary {
  users: number;
  brokers: number;
  strategies: number;
  open_positions: number;
  trades: number;
  kill_switch: boolean;
  live_enabled: boolean;
  paper_feed_attached: boolean;
}

export interface RiskState {
  kill_switch: boolean;
  master_live_enabled: boolean;
  max_daily_loss: number;
  max_trades_per_day: number;
  max_order_qty: number;
}

export interface SchedulerState {
  enabled: boolean;
  start_time: string;
  stop_time: string;
  weekdays_only: boolean;
  auto_start_paper: boolean;
  auto_stop_paper: boolean;
  market_open_now: boolean;
  server_time_ist: string;
}

export interface AccountMetric {
  account_id: string;
  username: string;
  mobile: string;
  email: string;
  broker: string;
  connected: boolean;
  strategies: string;
  today_pnl: number;
  overall_pnl: number;
  current_pnl: number;
}

export interface BacktestResult {
  backtest_id: string;
  strategy_name: string;
  symbol: string;
  timeframe: string;
  date_from: string;
  date_to: string;
  capital: number;
  total_trades: number;
  wins: number;
  losses: number;
  win_rate: number;
  net_pnl: number;
  ending_capital: number;
  return_pct: number;
  max_drawdown: number;
  profit_factor: number | null;
  execution_resolution: string;
  execution_accuracy: string;
  trades: Array<Record<string, unknown>>;
}

export interface AuditCombined {
  trades: number;
  stored_net_pnl: number;
  recalc_net_pnl: number;
  pnl_difference: number;
  mismatches: number;
}

export interface AuditGroupRow {
  strategy?: string;
  symbol?: string;
  trades: number;
  stored_net_pnl: number;
  recalc_net_pnl: number;
  pnl_difference: number;
  mismatches: number;
}

export interface AuditSummary {
  level: string;
  combined: AuditCombined;
  by_strategy?: AuditGroupRow[];
  by_symbol?: AuditGroupRow[];
  rows?: AuditGroupRow[];
}

export interface TelegramStatus {
  enabled: boolean;
  channel_username: string;
  strategy_id: string;
  capital: number;
  auto_execute: boolean;
  exit_on_first_target: boolean;
  bot_token_configured: boolean;
  telethon_configured: boolean;
  market_open: boolean;
  log_count: number;
  polling: boolean;
}

export interface TelegramLog {
  id: string;
  time: string;
  text: string;
  action: string;
  status: string;
  detail: string;
}

export interface SymbolRecord {
  segment: string;
  symbol: string;
  name: string;
  exchange: string;
  token: string;
  lot_size: number | null;
  tick_size: number | null;
  expiry: string | null;
  underlying: string | null;
  option_type: string | null;
  strike: number | null;
}

export interface FyersStatus {
  available: boolean;
  keys?: string[];
  feed?: { token_available: boolean; connected: boolean; error: string | null };
}

export interface FyersAccountStatus {
  account_id: string;
  display_name: string;
  broker?: string;
  available: boolean;
  connected: boolean;
  credentials_configured: boolean;
}

export interface Broker {
  id: string;
  user_id: string;
  broker: string;
  display_name: string;
  paper_enabled: boolean;
  live_enabled: boolean;
  connected: boolean;
}
