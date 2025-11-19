"use client";

import { ArrowDownRight, ArrowUpRight, BarChart3, TrendingUp } from "lucide-react";
import dayjs from "dayjs";
import { Area, AreaChart, CartesianGrid, XAxis, YAxis } from "recharts";
import type { NameType, ValueType } from "recharts/types/component/DefaultTooltipContent";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ChartContainer, ChartTooltip, ChartTooltipContent, ChartLegend, ChartLegendContent } from "@/components/ui/chart";
import { LeaderboardEntry, MetricsSeries, ModelSeries } from "@/lib/types/metrics";

interface MetricsChartProps {
  leaderboard: LeaderboardEntry[];
  series: MetricsSeries | null;
  seriesMulti?: ModelSeries[];
  loading: boolean;
  lastUpdate: string;
  windowHours?: number;
  accountId?: string | null;
  baseEquity?: number | null;
}

const formatCurrency = (value: number) =>
  `$${Math.abs(value).toLocaleString(undefined, {
    maximumFractionDigits: 2,
  })}`;

const chartConfig = {
  equity: {
    label: "Equity",
    color: "hsl(217, 91%, 60%)",
  },
};

export function MetricsChart({
  leaderboard,
  series,
  seriesMulti = [],
  loading,
  lastUpdate,
  windowHours,
  accountId,
  baseEquity,
}: MetricsChartProps) {
  if (loading) {
    return (
      <Card>
        <CardContent className="flex items-center justify-center h-[500px]">
          <div className="text-lg">Loading metrics...</div>
        </CardContent>
      </Card>
    );
  }

  // Build multi-series combined dataset if available
  const palette = [
    "hsl(217, 91%, 60%)",
    "hsl(142, 70%, 45%)",
    "hsl(0, 84%, 60%)",
    "hsl(48, 96%, 53%)",
    "hsl(280, 70%, 60%)",
  ];

  const modelKeys = seriesMulti.map((m, i) => ({
    key: m.model_id.replace(/[^a-zA-Z0-9_]+/g, "_"),
    label: m.model_id,
    color: palette[i % palette.length],
  }));

  const combinedData = (() => {
    if (!seriesMulti.length) return null;
    const buckets = new Map<string, any>();
    for (const m of seriesMulti) {
      const key = m.model_id.replace(/[^a-zA-Z0-9_]+/g, "_");
      for (const pt of m.series.points) {
        const time = dayjs(pt.timestamp).format("MM-DD HH:mm");
        const obj = buckets.get(time) || { time };
        obj[key] = pt.equity;
        buckets.set(time, obj);
      }
    }
    return Array.from(buckets.values());
  })();

  const singleData =
    series?.points.map((point) => ({
      ...point,
      time: dayjs(point.timestamp).format("MM-DD HH:mm"),
    })) ?? [];

  const latestPoint = series?.points.at(-1) ?? null;
  const pnlDelta = latestPoint?.cumulative_pnl ?? 0;
  const positiveDelta = pnlDelta >= 0;

  return (
    <Card className="h-full">
      <CardHeader className="pb-4">
        <div className="flex items-center justify-between gap-4">
          <div>
            <CardTitle className="text-lg flex items-center gap-2">
              <BarChart3 className="h-4 w-4 text-primary" />
              Strategy Metrics
            </CardTitle>
            <CardDescription className="text-xs space-y-1">
              {windowHours ? `Window - ${windowHours}h` : "Rolling window"}
              {accountId && <div>Account: <span className="font-mono">{accountId.slice(0, 8)}...</span></div>}
            </CardDescription>
          </div>
          <div className="text-right text-xs text-muted-foreground space-y-1">
            <div>Updated {lastUpdate || "—"}</div>
            {baseEquity && (
              <div>Base Equity {formatCurrency(baseEquity)}</div>
            )}
          </div>
        </div>
      </CardHeader>
      <CardContent className="px-2 sm:px-4 pb-4 space-y-4">
        <div className="rounded-xl border border-border/70 bg-card/50 p-3">
          {seriesMulti.length && combinedData ? (
            <ChartContainer
              config={Object.fromEntries(
                modelKeys.map((mk) => [mk.key, { label: mk.label, color: mk.color }])
              )}
              className="h-[280px]"
            >
              <AreaChart data={combinedData} margin={{ left: 12, right: 12, top: 10, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" className="stroke-border/40" />
                <XAxis dataKey="time" minTickGap={36} tickLine={false} axisLine={false} tickFormatter={(value: string) => value.slice(0, 11)} />
                <YAxis tickLine={false} axisLine={false} width={60} tickFormatter={(value: number) => `$${value.toLocaleString(undefined, { maximumFractionDigits: 0 })}`} />
                <ChartTooltip
                  content={
                    <ChartTooltipContent
                      labelFormatter={(_, payload) => payload?.[0]?.payload?.time}
                      formatter={(value: ValueType, name?: NameType) => {
                        const numeric = typeof value === "number" ? value : Number(value ?? 0);
                        const display = Number.isFinite(numeric) ? numeric : 0;
                        const label = modelKeys.find((mk) => mk.key === name)?.label || (name as string);
                        return [`$${display.toLocaleString(undefined, { maximumFractionDigits: 2 })}`, label];
                      }}
                    />
                  }
                />
                {modelKeys.map((mk) => (
                  <Area
                    key={mk.key}
                    type="monotone"
                    dataKey={mk.key}
                    stroke={mk.color}
                    strokeWidth={2}
                    fill="none"
                    isAnimationActive={false}
                    dot={false}
                    connectNulls
                  />
                ))}
                <ChartLegend content={<ChartLegendContent />} />
              </AreaChart>
            </ChartContainer>
          ) : singleData.length ? (
            <ChartContainer config={chartConfig} className="h-[280px]">
              <AreaChart data={singleData} margin={{ left: 12, right: 12, top: 10, bottom: 0 }}>
                <defs>
                  <linearGradient id="equityFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="hsl(217, 91%, 60%)" stopOpacity={0.45} />
                    <stop offset="95%" stopColor="hsl(217, 91%, 60%)" stopOpacity={0.05} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" className="stroke-border/40" />
                <XAxis
                  dataKey="time"
                  minTickGap={36}
                  tickLine={false}
                  axisLine={false}
                  tickFormatter={(value: string) => value.slice(0, 11)}
                />
                <YAxis
                  dataKey="equity"
                  tickLine={false}
                  axisLine={false}
                  width={60}
                  tickFormatter={(value: number) => `$${value.toLocaleString(undefined, { maximumFractionDigits: 0 })}`}
                />
                <ChartTooltip
                  content={
                    <ChartTooltipContent
                      labelFormatter={(_, payload) => payload?.[0]?.payload?.time}
                      formatter={(value: ValueType, name?: NameType) => {
                        const numeric = typeof value === "number" ? value : Number(value ?? 0);
                        const display = Number.isFinite(numeric) ? numeric : 0;
                        return [`$${display.toLocaleString(undefined, { maximumFractionDigits: 2 })}`, name ?? "Equity"];
                      }}
                    />
                  }
                />
                <Area
                  type="monotone"
                  dataKey="equity"
                  stroke="hsl(217, 91%, 60%)"
                  strokeWidth={2}
                  fill="url(#equityFill)"
                  isAnimationActive={false}
                  dot={false}
                />
              </AreaChart>
            </ChartContainer>
          ) : (
            <div className="h-[200px] flex items-center justify-center text-sm text-muted-foreground">
              No equity curve data yet. Seed trades to populate metrics.
            </div>
          )}
        </div>

        {seriesMulti.length && combinedData ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {seriesMulti.map((m) => {
              const mk = modelKeys.find((k) => k.label === m.model_id);
              const last = m.series.points.at(-1) || null;
              const pnl = last?.cumulative_pnl ?? 0;
              const eq = last?.equity ?? 0;
              const dd = (last?.drawdown_pct ?? 0) * 100;
              const ret = (last?.return_pct ?? 0) * 100;
              const positive = pnl >= 0;
              const TrendIcon = positive ? ArrowUpRight : ArrowDownRight;
              return (
                <div key={m.model_id} className="rounded-lg border border-border/60 bg-card/40 p-4 flex items-center justify-between">
                  <div>
                    <div className="text-[11px] text-muted-foreground uppercase tracking-wide">
                      {m.model_id}
                    </div>
                    <div
                      className={`text-xl font-mono font-semibold flex items-center gap-2 ${
                        positive ? "text-green-500" : "text-red-500"
                      }`}
                    >
                      <TrendIcon className="h-4 w-4" />
                      {formatCurrency(pnl)}
                    </div>
                  </div>
                  <div className="text-right text-[11px] text-muted-foreground space-y-1">
                    <div className="flex items-center gap-1 text-foreground">
                      <TrendingUp className="h-3 w-3" />
                      Equity {formatCurrency(eq)}
                    </div>
                    <div>Drawdown {dd.toFixed(2)}%</div>
                    <div>Return {ret.toFixed(2)}%</div>
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="rounded-lg border border-border/60 bg-card/40 p-4 flex items-center justify-between">
            <div>
              <div className="text-xs text-muted-foreground uppercase tracking-wide">
                Net PnL (Window)
              </div>
              <div className={`text-2xl font-mono font-semibold flex items-center gap-2 ${positiveDelta ? "text-green-500" : "text-red-500"}`}>
                {positiveDelta ? <ArrowUpRight className="h-5 w-5" /> : <ArrowDownRight className="h-5 w-5" />}
                {formatCurrency(pnlDelta)}
              </div>
            </div>
            {latestPoint && (
              <div className="text-right text-xs text-muted-foreground space-y-1">
                <div className="flex items-center gap-1 text-foreground">
                  <TrendingUp className="h-3 w-3" />
                  Equity {formatCurrency(latestPoint.equity)}
                </div>
                <div>Drawdown {(latestPoint.drawdown_pct * 100).toFixed(2)}%</div>
                <div>Return {(latestPoint.return_pct * 100).toFixed(2)}%</div>
              </div>
            )}
          </div>
        )}

        <div>
          <div className="text-xs text-muted-foreground uppercase tracking-wide mb-2">
            Leaderboard
          </div>
          {leaderboard.length ? (
            <div className="space-y-3">
              {leaderboard.map((entry, index) => {
                const positive = entry.pnl >= 0;
                const TrendIcon = positive ? ArrowUpRight : ArrowDownRight;
                return (
                  <div
                    key={`${entry.model_id}-${index}`}
                    className="flex items-center justify-between gap-4 rounded-lg border border-border/60 bg-background/20 px-4 py-3"
                  >
                    <div className="flex items-center gap-3">
                      <span className="text-xs font-semibold text-muted-foreground w-6 text-center">
                        #{index + 1}
                      </span>
                      <div>
                        <div className="text-sm font-semibold leading-tight">
                          {entry.model_id}
                        </div>
                        <div className="text-xs text-muted-foreground">
                          Trades {entry.trade_count} · Max DD {formatCurrency(entry.max_drawdown)}
                        </div>
                      </div>
                    </div>
                    <div className="text-right">
                      <div
                        className={`flex items-center justify-end gap-1 text-sm font-mono font-bold ${
                          positive ? "text-green-500" : "text-red-500"
                        }`}
                      >
                        <TrendIcon className="h-4 w-4" />
                        {positive ? "+" : "-"}
                        {formatCurrency(entry.pnl)}
                      </div>
                      <div className="text-[11px] text-muted-foreground">
                        Sharpe {entry.sharpe.toFixed(2)}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="h-[120px] flex items-center justify-center text-muted-foreground text-sm">
              No leaderboard data available yet.
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
