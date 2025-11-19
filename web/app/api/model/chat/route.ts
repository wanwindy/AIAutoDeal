import { NextResponse } from "next/server";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ||
  process.env.API_BASE ||
  "http://localhost:8080";

interface BackendLog {
  id: number;
  trader_id: string;
  model_id: string;
  account_id: string | null;
  symbol: string;
  action: string;
  message: string;
  payload: Record<string, unknown> | null;
  created_at: string;
}

interface Trading {
  id: string;
  symbol: string;
  operation: "Buy" | "Sell" | "Hold";
  leverage?: number | null;
  amount?: number | null;
  pricing?: number | null;
  stopLoss?: number | null;
  takeProfit?: number | null;
  createdAt: string;
}

interface Chat {
  id: string;
  model: string;
  chat: string;
  reasoning: string;
  userPrompt: string;
  tradings: Trading[];
  createdAt: string;
  updatedAt: string;
}

async function fetchLogs(): Promise<BackendLog[]> {
  const response = await fetch(`${API_BASE}/ai/logs?limit=200`, {
    cache: "no-store",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`Backend error: ${response.status} ${response.statusText}`);
  }
  return response.json() as Promise<BackendLog[]>;
}

function summarizePayload(payload: Record<string, unknown> | null | undefined): string {
  if (!payload) return "";
  const entries = Object.entries(payload).slice(0, 3);
  if (!entries.length) return "";
  const segments = entries.map(([key, value]) => {
    if (typeof value === "number") return `${key}=${value.toFixed(3)}`.replace(/\.?0+$/, "");
    if (typeof value === "boolean") return `${key}=${value ? "true" : "false"}`;
    if (typeof value === "string") return `${key}=${value}`;
    return `${key}=${JSON.stringify(value)}`;
  });
  return segments.join(", ");
}

function toOperation(payload: Record<string, unknown> | null | undefined): Trading["operation"] {
  if (!payload) return "Hold";
  const qtyRaw = payload.quantity ?? payload.fill_qty ?? payload.size;
  if (typeof qtyRaw !== "number") return "Hold";
  if (qtyRaw > 0) return "Buy";
  if (qtyRaw < 0) return "Sell";
  return "Hold";
}

export const GET = async () => {
  try {
    const logs = await fetchLogs();
    if (!logs.length) {
      return NextResponse.json({ data: [], success: true });
    }

    const grouped = new Map<string, BackendLog[]>();
    for (const log of logs) {
      const key = `${log.model_id}::${log.trader_id}`;
      if (!grouped.has(key)) {
        grouped.set(key, []);
      }
      grouped.get(key)!.push(log);
    }

    const chats: Chat[] = Array.from(grouped.entries()).map(([key, entries]) => {
      const [modelId, traderId] = key.split("::");
      const sorted = [...entries].sort(
        (a, b) =>
          new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
      );
      const latest = sorted.at(-1)!;
      const logLines = sorted
        .slice(-8)
        .map((log) => {
          const payloadSummary = summarizePayload(log.payload);
          const ts = new Date(log.created_at).toLocaleTimeString("en-US", {
            hour: "2-digit",
            minute: "2-digit",
          });
          return `- **${log.action}** · ${ts} · ${log.message}${payloadSummary ? ` _( ${payloadSummary} )_` : ""}`;
        })
        .join("\n");

      const tradings: Trading[] = sorted
        .filter((log) => ["EXECUTION", "FILL", "DECISION"].includes(log.action.toUpperCase()))
        .slice(-10)
        .map((log) => {
          const payload = log.payload ?? {};
          const operation = toOperation(payload);
          const quantity = typeof payload.quantity === "number" ? payload.quantity : typeof payload.fill_qty === "number" ? payload.fill_qty : null;
          const price = typeof payload.fill_price === "number" ? payload.fill_price : typeof payload.limit_price === "number" ? payload.limit_price : null;
          return {
            id: `${log.id}`,
            symbol: log.symbol,
            operation,
            amount: quantity,
            pricing: price,
            leverage: typeof payload.leverage === "number" ? payload.leverage : null,
            stopLoss: typeof payload.stop_loss === "number" ? payload.stop_loss : null,
            takeProfit: typeof payload.take_profit === "number" ? payload.take_profit : null,
            createdAt: log.created_at,
          };
        });

      return {
        id: `${latest.account_id ?? "n/a"}-${modelId}`,
        model: modelId,
        chat: logLines || `- No recent activity for **${modelId}**`,
        reasoning: `- Trader profile: **${traderId || "unknown"}**\n- Log entries: ${sorted.length}\n- Latest event: ${latest.action} @ ${latest.symbol}`,
        userPrompt: "Aggregated from AI trader log stream.",
        tradings,
        createdAt: latest.created_at,
        updatedAt: latest.created_at,
      };
    });

    chats.sort(
      (a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime(),
    );

    return NextResponse.json({
      data: chats,
      success: true,
    });
  } catch (error) {
    console.error("Failed to build model chat feed:", error);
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
