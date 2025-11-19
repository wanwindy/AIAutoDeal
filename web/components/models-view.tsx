"use client";

import { useEffect, useState, useCallback } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChevronDown, TrendingUp, TrendingDown, Minus } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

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

type TabType = "completed-trades" | "model-chat";

export function ModelsView() {
  const [activeTab, setActiveTab] = useState<TabType>("model-chat");
  const [chats, setChats] = useState<Chat[]>([]);
  const [loading, setLoading] = useState(true);
  const [expandedChatId, setExpandedChatId] = useState<string | null>(null);

  const fetchChats = useCallback(async () => {
    try {
      const response = await fetch("/api/model/chat");
      if (!response.ok) return;
      const data = await response.json();
      setChats(data.data || []);
      setLoading(false);
    } catch (err) {
      console.error("Error fetching chats:", err);
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchChats();
    const interval = setInterval(fetchChats, 30000);
    return () => clearInterval(interval);
  }, [fetchChats]);

  const completedTrades = chats.flatMap((chat) =>
    chat.tradings
      .filter((t) => t.operation === "Buy" || t.operation === "Sell")
      .map((t) => ({ ...t, chatId: chat.id, model: chat.model }))
  );

  const renderOperationIcon = (operation: string) => {
    switch (operation) {
      case "Buy":
        return <TrendingUp className="h-4 w-4 text-green-500" />;
      case "Sell":
        return <TrendingDown className="h-4 w-4 text-red-500" />;
      case "Hold":
        return <Minus className="h-4 w-4 text-yellow-500" />;
      default:
        return null;
    }
  };

  const renderCompletedTrades = () => {
    if (loading) return <div className="text-center py-8 text-sm">Loading trades...</div>;
    if (completedTrades.length === 0) {
      return <div className="text-center py-8 text-muted-foreground text-sm">No completed trades yet</div>;
    }
    return (
      <div className="space-y-3">
        <div className="text-xs text-muted-foreground mb-2">
          {completedTrades.length} completed trade{completedTrades.length > 1 ? "s" : ""}
        </div>
        {completedTrades.map((trade, idx) => (
          <Card key={`${trade.id}-${idx}`} className="overflow-hidden">
            <CardContent className="p-4">
              <div className="flex items-center justify-between mb-3 pb-3 border-b">
                <div className="flex items-center gap-2">
                  {renderOperationIcon(trade.operation)}
                  <span className="font-bold text-base">{trade.operation.toUpperCase()}</span>
                  <span className="font-mono font-bold text-base">{trade.symbol}</span>
                </div>
                <div className="text-xs text-muted-foreground">
                  {new Date(trade.createdAt).toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3 text-sm">
                {trade.pricing && (
                  <div className="space-y-1">
                    <div className="text-xs text-muted-foreground font-medium">{trade.operation === "Buy" ? "Entry Price" : "Exit Price"}</div>
                    <div className="font-mono font-bold text-base">${trade.pricing.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</div>
                  </div>
                )}
                {trade.amount && (
                  <div className="space-y-1">
                    <div className="text-xs text-muted-foreground font-medium">Amount</div>
                    <div className="font-mono font-semibold">{trade.amount} {trade.symbol?.includes("/") ? "units" : trade.symbol}</div>
                  </div>
                )}
                {trade.leverage && (
                  <div className="space-y-1">
                    <div className="text-xs text-muted-foreground font-medium">Leverage</div>
                    <div className="font-mono font-semibold text-purple-600">{trade.leverage}x</div>
                  </div>
                )}
                {trade.pricing && trade.amount && (
                  <div className="space-y-1">
                    <div className="text-xs text-muted-foreground font-medium">Total Value</div>
                    <div className="font-mono font-bold text-base">${(trade.pricing * trade.amount).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</div>
                  </div>
                )}
                {trade.stopLoss && (
                  <div className="space-y-1">
                    <div className="text-xs text-muted-foreground font-medium">Stop Loss</div>
                    <div className="font-mono font-semibold text-red-500">${trade.stopLoss.toLocaleString()}</div>
                  </div>
                )}
                {trade.takeProfit && (
                  <div className="space-y-1">
                    <div className="text-xs text-muted-foreground font-medium">Take Profit</div>
                    <div className="font-mono font-semibold text-green-500">${trade.takeProfit.toLocaleString()}</div>
                  </div>
                )}
              </div>
              <div className="mt-3 pt-3 border-t">
                <div className="text-xs text-muted-foreground">
                  Model: <span className="font-medium text-foreground">{(trade as any).model}</span>
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    );
  };

  const renderModelChat = () => {
    if (loading) return <div className="text-center py-8 text-sm">Loading chats...</div>;
    if (chats.length === 0) return <div className="text-center py-8 text-muted-foreground text-sm">No chat history yet</div>;
    return (
      <div className="space-y-4">
        {chats.map((chat) => {
          const isExpanded = expandedChatId === chat.id;
          const decisions = chat.tradings;
          return (
            <Card key={chat.id} className="overflow-hidden max-w-[600px]">
              <div className="p-4">
                <div className="flex items-start justify-between gap-4 mb-3">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-2">
                      <h3 className="font-semibold text-sm">{chat.model}</h3>
                      <span className="text-xs text-muted-foreground">• {decisions.length} decision{decisions.length !== 1 ? "s" : ""}</span>
                    </div>
                    <div className={`prose prose-sm max-w-none dark:prose-invert text-xs ${isExpanded ? "" : "line-clamp-2"}`}>
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{chat.chat}</ReactMarkdown>
                    </div>
                  </div>
                  <div className="text-xs text-muted-foreground whitespace-nowrap">
                    {new Date(chat.createdAt).toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}
                  </div>
                </div>
                {isExpanded && (
                  <div className="space-y-3">
                    <div>
                      <div className="text-xs text-muted-foreground mb-1">AI Reasoning</div>
                      <div className="prose prose-sm max-w-none dark:prose-invert text-xs">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>{chat.reasoning}</ReactMarkdown>
                      </div>
                    </div>
                    {decisions.length > 0 && (
                      <div className="space-y-2">
                        <div className="text-xs text-muted-foreground">Decisions</div>
                        {decisions.map((decision, idx) => (
                          <div key={`${chat.id}-decision-${idx}`} className="flex items-start justify-between gap-4 p-3 rounded-lg border">
                            <div className="flex-1">
                              <div className="flex items-center gap-2 text-sm font-semibold">
                                {renderOperationIcon(decision.operation)}
                                <span>{decision.operation.toUpperCase()}</span>
                                <span className="font-mono">{decision.symbol}</span>
                              </div>
                              <div className="text-xs text-muted-foreground">
                                {new Date(decision.createdAt).toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}
                              </div>
                            </div>
                            <div className="text-right text-xs">
                              {decision.pricing && (
                                <div className="flex justify-between items-center">
                                  <span className="text-muted-foreground">Price:</span>
                                  <span className="font-mono font-bold">${decision.pricing.toLocaleString()}</span>
                                </div>
                              )}
                              {decision.amount && (
                                <div className="flex justify-between items-center">
                                  <span className="text-muted-foreground">Amount:</span>
                                  <span className="font-mono font-semibold">{decision.amount}</span>
                                </div>
                              )}
                              {decision.pricing && decision.amount && (
                                <div className="flex justify-between items-center pt-1.5 mt-1.5 border-t border-current/20">
                                  <span className="text-muted-foreground font-semibold">Total:</span>
                                  <span className="font-mono font-bold">${(decision.pricing * decision.amount).toLocaleString()}</span>
                                </div>
                              )}
                              {(decision.stopLoss || decision.takeProfit) && (
                                <div className="pt-1.5 mt-1.5 border-t border-current/20 space-y-1">
                                  {decision.stopLoss && (
                                    <div className="flex justify-between items-center">
                                      <span className="text-muted-foreground">Stop Loss:</span>
                                      <span className="font-mono font-semibold text-red-500">${decision.stopLoss.toLocaleString()}</span>
                                    </div>
                                  )}
                                  {decision.takeProfit && (
                                    <div className="flex justify-between items-center">
                                      <span className="text-muted-foreground">Take Profit:</span>
                                      <span className="font-mono font-semibold text-green-500">${decision.takeProfit.toLocaleString()}</span>
                                    </div>
                                  )}
                                </div>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
              <button onClick={() => setExpandedChatId(isExpanded ? null : chat.id)} className="w-full border-t px-4 py-2 text-xs text-muted-foreground hover:bg-muted/50 transition-colors flex items-center justify-center gap-2">
                <span>{isExpanded ? "Show less" : "Expand more"}</span>
                <ChevronDown className={`h-3 w-3 transition-transform ${isExpanded ? "rotate-180" : ""}`} />
              </button>
            </Card>
          );
        })}
      </div>
    );
  };

  return (
    <Card className="h-full flex flex-col overflow-hidden">
      <CardHeader className="pb-3 flex-shrink-0">
        <CardTitle className="text-lg">Model Activity</CardTitle>
        <CardDescription className="text-xs">Real-time trading decisions and AI reasoning</CardDescription>
      </CardHeader>
      <CardContent className="flex-1 flex flex-col px-4 pb-4 min-h-0">
        <div className="flex gap-2 border-b mb-4 flex-shrink-0">
          <button onClick={() => setActiveTab("model-chat")} className={`pb-2 px-3 text-xs font-medium transition-colors ${activeTab === "model-chat" ? "border-b-2 border-primary text-primary" : "text-muted-foreground hover:text-foreground"}`}>
            CHAT
          </button>
          <button onClick={() => setActiveTab("completed-trades")} className={`pb-2 px-3 text-xs font-medium transition-colors ${activeTab === "completed-trades" ? "border-b-2 border-primary text-primary" : "text-muted-foreground hover:text-foreground"}`}>
            TRADES
          </button>
        </div>
        <div className="flex-1 overflow-y-auto min-h-0 -mx-4 px-4">
          {activeTab === "model-chat" && renderModelChat()}
          {activeTab === "completed-trades" && renderCompletedTrades()}
        </div>
      </CardContent>
    </Card>
  );
}

