"use client";

import { useEffect, useState, useCallback, useMemo } from "react";
import { MetricsChart } from "@/components/metrics-chart";
import { CryptoCard } from "@/components/crypto-card";
import { ModelsView } from "@/components/models-view";
import { Card } from "@/components/ui/card";
import { MarketState } from "@/lib/trading/current-market-state";
import { LeaderboardEntry, MetricsSeries, ModelSeries } from "@/lib/types/metrics";

type PricingKey = "btc" | "eth" | "sol" | "doge" | "bnb";
type CryptoPricing = Partial<Record<PricingKey, MarketState>>;
const PRICE_CARD_CONFIG: Array<{ key: PricingKey; symbol: string; name: string; format: (value: number) => string }> = [
  { key: "btc", symbol: "BTC", name: "Bitcoin", format: (value) => `$${value.toLocaleString()}` },
  { key: "eth", symbol: "ETH", name: "Ethereum", format: (value) => `$${value.toLocaleString()}` },
  { key: "sol", symbol: "SOL", name: "Solana", format: (value) => `$${value.toLocaleString()}` },
  { key: "bnb", symbol: "BNB", name: "BNB", format: (value) => `$${value.toLocaleString()}` },
  { key: "doge", symbol: "DOGE", name: "Dogecoin", format: (value) => `$${value.toFixed(4)}` },
];

interface MetricsResponse {
  data: LeaderboardEntry[];
  series?: MetricsSeries | null;
  series_multi?: ModelSeries[];
  success: boolean;
  meta?: {
    windowHours?: number;
    accountId?: string | null;
    baseEquity?: number | null;
  };
}

interface PricingResponse {
  data: {
    pricing: CryptoPricing;
  };
  success: boolean;
  meta?: {
    missing: string[];
  };
}

export default function Home() {
  const [leaderboard, setLeaderboard] = useState<LeaderboardEntry[]>([]);
  const [metricsWindow, setMetricsWindow] = useState<number>(72);
  const [metricsSeries, setMetricsSeries] = useState<MetricsSeries | null>(null);
  const [modelSeries, setModelSeries] = useState<ModelSeries[]>([]);
  const [accountMeta, setAccountMeta] = useState<{
    accountId: string | null;
    baseEquity: number | null;
  }>({ accountId: null, baseEquity: null });
  const [pricing, setPricing] = useState<CryptoPricing | null>(null);
  const [loading, setLoading] = useState(true);
  const [lastUpdate, setLastUpdate] = useState<string>("");
  const [selectedModels, setSelectedModels] = useState<string[]>([]);

  const fetchMetrics = useCallback(async (models?: string[], windowHrs?: number) => {
    try {
      const url = new URL("/api/metrics", window.location.origin);
      if (models && models.length) {
        url.searchParams.set("models", models.join(","));
      }
      if (windowHrs && Number.isFinite(windowHrs)) {
        url.searchParams.set("window_hours", String(windowHrs));
      }
      const response = await fetch(url.toString());
      if (!response.ok) {
        setLoading(false);
        return;
      }

      const data: MetricsResponse = await response.json();
      if (data.success && Array.isArray(data.data)) {
        const sorted = [...data.data].sort((a, b) => b.pnl - a.pnl);
        setLeaderboard(sorted);
        setMetricsSeries(data.series ?? null);
        setModelSeries(Array.isArray(data.series_multi) ? data.series_multi : []);
        if (data.meta?.windowHours) {
          setMetricsWindow(data.meta.windowHours);
        }
        setAccountMeta({
          accountId: data.meta?.accountId ?? null,
          baseEquity: data.meta?.baseEquity ?? null,
        });
        setLastUpdate(new Date().toLocaleTimeString());
      }
    } catch (err) {
      console.error("Error fetching metrics:", err);
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchPricing = useCallback(async () => {
    try {
      const response = await fetch("/api/pricing");
      if (!response.ok) return;

      const data: PricingResponse = await response.json();
      const latest = data?.data?.pricing ?? {};
      if (Object.keys(latest).length > 0) {
        setPricing((prev) => ({ ...(prev ?? {}), ...latest }));
      }
    } catch (err) {
      console.error("Error fetching pricing:", err);
    }
  }, []);

  useEffect(() => {
    fetchMetrics(selectedModels, metricsWindow);
    fetchPricing();
    const metricsInterval = setInterval(() => fetchMetrics(selectedModels, metricsWindow), 10000);
    const pricingInterval = setInterval(fetchPricing, 10000);
    return () => {
      clearInterval(metricsInterval);
      clearInterval(pricingInterval);
    };
  }, [fetchMetrics, fetchPricing, selectedModels, metricsWindow]);

  const availableModels = useMemo(
    () => Array.from(new Set(leaderboard.map((e) => e.model_id))),
    [leaderboard]
  );

  useEffect(() => {
    if (availableModels.length && selectedModels.length === 0) {
      const env = process.env.NEXT_PUBLIC_VISIBLE_MODELS;
      const initial = env
        ? env.split(",").map((s) => s.trim()).filter(Boolean)
        : availableModels;
      setSelectedModels(initial);
    }
  }, [availableModels, selectedModels.length]);

  const topModel = leaderboard[0];

  return (
    <div className="min-h-screen bg-background p-4 md:p-8">
      <div className="max-w-[1600px] mx-auto space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-4xl font-bold tracking-tight">
              AIAutoDeal LIVE
              <span className="text-muted-foreground text-sm ml-2">
                powered by FastAPI backend
              </span>
            </h1>
            <p className="text-muted-foreground mt-2">
              Real-time strategy leaderboard, pricing, and execution logs
            </p>
          </div>
          {lastUpdate && (
            <div className="text-right">
              <div className="text-sm text-muted-foreground">Last updated</div>
              <div className="text-lg font-mono">{lastUpdate}</div>
            </div>
          )}
        </div>

        <div className="flex gap-8 border-b pb-4">
          <button className="text-sm font-medium border-b-2 border-primary pb-2">
            LIVE
          </button>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          {PRICE_CARD_CONFIG.map(({ key, symbol, name, format }) => {
            const snapshot = pricing?.[key];
            if (snapshot) {
              return <CryptoCard key={key} symbol={symbol} name={name} price={format(snapshot.current_price)} />;
            }
            return (
              <Card key={key} className="p-4 animate-pulse">
                <div className="h-20 bg-muted rounded" />
              </Card>
            );
          })}
        </div>

        <div className="flex flex-row gap-6">
          <div className="flex-[2] space-y-3">
            {/* Window selector */}
            <Card className="p-3">
              <div className="text-xs text-muted-foreground uppercase tracking-wide mb-2">Window</div>
              <div className="flex items-center gap-2">
                {[24, 72, 168].map((h) => (
                  <button
                    key={h}
                    onClick={() => setMetricsWindow(h)}
                    className={`px-3 py-1.5 rounded border text-xs font-medium ${
                      metricsWindow === h ? "bg-primary text-primary-foreground border-primary" : "border-border hover:bg-muted"
                    }`}
                  >
                    {h === 168 ? "7d" : `${h}h`}
                  </button>
                ))}
              </div>
            </Card>
            {availableModels.length > 0 && (
              <Card className="p-3">
                <div className="text-xs text-muted-foreground uppercase tracking-wide mb-2">Models</div>
                <div className="flex flex-wrap gap-3">
                  {availableModels.map((m) => {
                    const checked = selectedModels.includes(m);
                    return (
                      <label key={m} className="flex items-center gap-2 text-sm">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) => {
                            setSelectedModels((prev) => {
                              if (e.target.checked) return Array.from(new Set([...prev, m]));
                              return prev.filter((x) => x !== m);
                            });
                          }}
                        />
                        <span className="font-mono">{m}</span>
                      </label>
                    );
                  })}
                </div>
              </Card>
            )}
            <MetricsChart
              leaderboard={leaderboard}
              series={metricsSeries}
              seriesMulti={modelSeries}
              loading={loading}
              lastUpdate={lastUpdate}
              windowHours={metricsWindow}
              accountId={accountMeta.accountId}
              baseEquity={accountMeta.baseEquity}
            />
          </div>
          <div className="flex-1">
            <ModelsView />
          </div>
        </div>

        <div className="text-center text-sm text-muted-foreground pt-8 border-t">
          <p>
            HIGHEST: 🏆{" "}
            {topModel ? `${topModel.model_id} - $${topModel.pnl.toLocaleString(undefined, { maximumFractionDigits: 2 })}` : "No trades yet"}
          </p>
          <p className="mt-2">AIAutoDeal - Real-time AI Trading Platform</p>
        </div>
      </div>
    </div>
  );
}
