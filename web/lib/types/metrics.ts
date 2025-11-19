export interface LeaderboardEntry {
  model_id: string;
  pnl: number;
  sharpe: number;
  max_drawdown: number;
  trade_count: number;
}

export interface MetricsSeriesPoint {
  timestamp: string;
  equity: number;
  cumulative_pnl: number;
  return_pct: number;
  drawdown_pct: number;
}

export interface MetricsSeries {
  account_id: string;
  base_equity: number;
  points: MetricsSeriesPoint[];
}

export interface ModelSeries {
  model_id: string;
  series: MetricsSeries;
}
