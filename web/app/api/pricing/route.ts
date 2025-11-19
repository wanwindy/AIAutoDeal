import { NextResponse } from "next/server";
import { MarketState } from "@/lib/trading/current-market-state";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ||
  process.env.API_BASE ||
  "http://localhost:8080";

const SYMBOLS = [
  { key: "btc", symbol: "BTC/USDT", label: "Bitcoin" },
  { key: "eth", symbol: "ETH/USDT", label: "Ethereum" },
  { key: "sol", symbol: "SOL/USDT", label: "Solana" },
  { key: "doge", symbol: "DOGE/USDT", label: "Dogecoin" },
  { key: "bnb", symbol: "BNB/USDT", label: "BNB" },
] as const;

async function fetchPrices(symbols: string[]): Promise<Record<string, number | null>> {
  const url = new URL(`${API_BASE}/market/prices`);
  url.searchParams.set("symbols", symbols.join(","));
  url.searchParams.set("exchange", "binance");
  const res = await fetch(url.toString(), { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch prices: ${res.status}`);
  return (await res.json()) as Record<string, number | null>;
}

function emptyState(price: number): MarketState {
  return {
    current_price: price,
    current_ema20: 0,
    current_macd: 0,
    current_rsi: 0,
    open_interest: { latest: 0, average: 0 },
    funding_rate: 0,
    intraday: { mid_prices: [], ema_20: [], macd: [], rsi_7: [], rsi_14: [] },
    longer_term: {
      ema_20: 0,
      ema_50: 0,
      atr_3: 0,
      atr_14: 0,
      current_volume: 0,
      average_volume: 0,
      macd: [],
      rsi_14: [],
    },
  };
}

export const GET = async () => {
  try {
    const prices = await fetchPrices(SYMBOLS.map((s) => s.symbol));
    const pricing: Record<string, MarketState> = {};
    const missing: string[] = [];
    for (const { key, symbol } of SYMBOLS) {
      const value = prices[symbol];
      if (typeof value === "number" && Number.isFinite(value) && value > 0) {
        pricing[key] = emptyState(value);
      } else {
        missing.push(symbol);
      }
    }
    return NextResponse.json({
      data: { pricing },
      success: missing.length === 0,
      meta: { missing },
    });
  } catch (error) {
    console.error("Error fetching pricing:", error);
    return NextResponse.json(
      { data: { pricing: {} }, success: false, error: "Failed to fetch pricing" },
      { status: 502 }
    );
  }
};
