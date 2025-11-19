"""
Leaderboard computation logic.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Sequence

import pandas as pd
from pydantic import BaseModel

from aiautodeal.db.session import get_session
from aiautodeal.models import Order, Trade


class LeaderboardEntry(BaseModel):
    model_id: str
    pnl: float
    sharpe: float
    max_drawdown: float
    trade_count: int


class LeaderboardService:
    def build(self, window: timedelta) -> Sequence[LeaderboardEntry]:
        cutoff = datetime.utcnow() - window
        with get_session() as session:
            trades = (
                session.query(Trade, Order)
                .join(Order, Trade.order_id == Order.id)
                .filter(Order.created_at >= cutoff)
                .all()
            )

        if not trades:
            return []

        df = pd.DataFrame(
            [
                {
                    "model_id": order.model_id,
                    "pnl": trade.fill_price * trade.fill_qty * (1 if order.side == "SELL" else -1),
                    "timestamp": trade.exec_ts,
                }
                for trade, order in trades
            ]
        )

        leaderboard: list[LeaderboardEntry] = []
        for model_id, group in df.groupby("model_id"):
            pnl_series = group.sort_values("timestamp")["pnl"]
            cumulative = pnl_series.cumsum()
            sharpe = pnl_series.mean() / (pnl_series.std() or 1e-6)
            max_drawdown = (cumulative.cummax() - cumulative).max()
            leaderboard.append(
                LeaderboardEntry(
                    model_id=str(model_id),
                    pnl=float(cumulative.iloc[-1]),
                    sharpe=float(sharpe),
                    max_drawdown=float(max_drawdown),
                    trade_count=len(group),
                )
            )
        leaderboard.sort(key=lambda entry: entry.pnl, reverse=True)
        return leaderboard
