import { NextResponse } from "next/server";
import type { MetricsSeries, ModelSeries } from "@/lib/types/metrics";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ||
  process.env.API_BASE ||
  "http://localhost:8080";

interface LeaderboardEntry {
  model_id: string;
  pnl: number;
  sharpe: number;
  max_drawdown: number;
  trade_count: number;
}

export const GET = async (request: Request) => {
  const { searchParams } = new URL(request.url);
  const rawWindow = searchParams.get("window_hours");
   const accountId = searchParams.get("account_id");
   const limit = searchParams.get("limit") ?? "240";
   const sample = searchParams.get("sample") ?? "uniform";
  const windowHours = Number.parseInt(rawWindow ?? "72", 10);
  const visibleEnv = process.env.NEXT_PUBLIC_VISIBLE_MODELS;
  const selected = searchParams.get("models") || visibleEnv || "";

  try {
    const leaderboardUrl = new URL(`${API_BASE}/metrics/leaderboard`);
    leaderboardUrl.searchParams.set(
      "window_hours",
      Number.isFinite(windowHours) && windowHours > 0
        ? windowHours.toString()
        : "72",
    );
    if (selected) {
      leaderboardUrl.searchParams.set("models", selected);
    }

    const seriesUrl = new URL(`${API_BASE}/metrics/series`);
    seriesUrl.searchParams.set("limit", limit);
    seriesUrl.searchParams.set("sample", sample);
    // Align series with leaderboard window using since
    if (Number.isFinite(windowHours) && windowHours > 0) {
      const sinceISO = new Date(Date.now() - windowHours * 3600 * 1000).toISOString();
      seriesUrl.searchParams.set("since", sinceISO);
    }
    if (accountId) {
      seriesUrl.searchParams.set("account_id", accountId);
    }

    const [leaderboardRes, seriesRes] = await Promise.all([
      fetch(leaderboardUrl.toString(), {
        cache: "no-store",
        headers: { Accept: "application/json" },
      }),
      fetch(seriesUrl.toString(), {
        cache: "no-store",
        headers: { Accept: "application/json" },
      }),
    ]);

    if (!leaderboardRes.ok) {
      throw new Error(`Backend error: ${leaderboardRes.status} ${leaderboardRes.statusText}`);
    }

    const leaderboard = (await leaderboardRes.json()) as LeaderboardEntry[];

    let series: MetricsSeries | null = null;
    const series_multi: ModelSeries[] = [];
    if (seriesRes.ok) {
      series = (await seriesRes.json()) as MetricsSeries;
    } else if (seriesRes.status !== 404) {
      throw new Error(`Metrics series failed: ${seriesRes.status} ${seriesRes.statusText}`);
    }

    // If selected models are provided, fetch per-model series for multi-curve display
    if (selected) {
      const models = selected.split(",").map((s) => s.trim()).filter(Boolean);
      if (models.length) {
        const requests = models.map((m) => {
          const url = new URL(`${API_BASE}/metrics/series`);
          url.searchParams.set("limit", limit);
          url.searchParams.set("sample", sample);
          url.searchParams.set("model_id", m);
          if (Number.isFinite(windowHours) && windowHours > 0) {
            const sinceISO = new Date(Date.now() - windowHours * 3600 * 1000).toISOString();
            url.searchParams.set("since", sinceISO);
          }
          if (accountId) url.searchParams.set("account_id", accountId);
          return fetch(url.toString(), { cache: "no-store", headers: { Accept: "application/json" } })
            .then(async (r) => (r.ok ? ((await r.json()) as MetricsSeries) : null))
            .then((s) => (s ? ({ model_id: m, series: s } as ModelSeries) : null))
            .catch(() => null);
        });
        const results = await Promise.all(requests);
        for (const item of results) {
          if (item) series_multi.push(item);
        }
        // If we have at least one model series, prefer the first for meta
        if (!series && series_multi.length) {
          series = series_multi[0].series;
        }
      }
    }

    return NextResponse.json(
      {
        data: leaderboard,
        series,
        series_multi,
        success: true,
        meta: {
          windowHours: Number.isFinite(windowHours) ? windowHours : 72,
          accountId: series?.account_id ?? null,
          baseEquity: series?.base_equity ?? null,
        },
      },
      { headers: { "Cache-Control": "no-store" } },
    );
  } catch (error) {
    console.error("Failed to fetch leaderboard metrics:", error);
    return NextResponse.json(
      {
        data: [],
        success: false,
        error: error instanceof Error ? error.message : "Unknown error",
      },
      { status: 502 },
    );
  }
};
