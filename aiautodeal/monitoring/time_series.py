"""
Utility helpers for building demo-friendly equity time series.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Iterable, Sequence
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import select

from aiautodeal.db.session import get_session
from aiautodeal.models import Account, Order, Trade


class MetricsSeriesPoint(BaseModel):
    timestamp: datetime
    equity: float
    cumulative_pnl: float
    return_pct: float
    drawdown_pct: float


class MetricsSeries(BaseModel):
    account_id: UUID
    base_equity: float
    points: list[MetricsSeriesPoint]


@dataclass(slots=True)
class _SeriesConfig:
    limit: int
    sample: str
    since: datetime | None


def build_equity_series(
    account_id: UUID | None = None,
    *,
    limit: int = 200,
    sample: str = "uniform",
    since: datetime | None = None,
    model_id: str | None = None,
) -> MetricsSeries:
    """
    Produce an equity curve using trade ledger data.
    Falls back to deterministic demo data when ledger is empty.
    """
    config = _SeriesConfig(limit=max(2, limit), sample=sample, since=since)
    with get_session() as session:
        account = _resolve_account(session, account_id)
        base_equity = float(account.equity or account.buying_power or 0.0) or 100_000.0

        stmt = select(Trade, Order).join(Order, Trade.order_id == Order.id).where(Order.account_id == account.id)
        if model_id:
            stmt = stmt.where(Order.model_id == model_id)
        stmt = stmt.order_by(Trade.exec_ts.asc())
        if config.since:
            stmt = stmt.where(Trade.exec_ts >= config.since)

        rows: Sequence[tuple[Trade, Order]] = session.execute(stmt).all()

    if not rows:
        points = list(_generate_demo_points(base_equity, config.limit))
        return MetricsSeries(account_id=account.id, base_equity=base_equity, points=points)

    points = list(_build_from_rows(rows, base_equity))
    sampled = _sample_points(points, config.limit, config.sample)
    return MetricsSeries(account_id=account.id, base_equity=base_equity, points=sampled)


def _resolve_account(session, account_id: UUID | None) -> Account:
    if account_id is not None:
        account = session.get(Account, account_id)
        if not account:
            raise ValueError(f"Account {account_id} not found")
        return account
    account = session.scalars(select(Account).order_by(Account.created_at.asc())).first()
    if not account:
        raise ValueError("No accounts available; seed sample data first.")
    return account


def _build_from_rows(rows: Sequence[tuple[Trade, Order]], base_equity: float) -> Iterable[MetricsSeriesPoint]:
    cash = base_equity
    positions: dict[str, float] = {}
    last_prices: dict[str, float] = {}
    peak = base_equity
    first_trade_ts = rows[0][0].exec_ts or datetime.utcnow() if rows else datetime.utcnow()
    yield MetricsSeriesPoint(
        timestamp=first_trade_ts - timedelta(minutes=1),
        equity=round(base_equity, 2),
        cumulative_pnl=0.0,
        return_pct=0.0,
        drawdown_pct=0.0,
    )
    for trade, order in rows:
        price = float(trade.fill_price or 0.0)
        qty = float(trade.fill_qty or 0.0)
        side = (order.side or "").upper()
        symbol = order.symbol or "UNKNOWN"
        if side in {"SELL", "SHORT"}:
            cash += price * qty
            positions[symbol] = positions.get(symbol, 0.0) - qty
        else:
            cash -= price * qty
            positions[symbol] = positions.get(symbol, 0.0) + qty
        if abs(positions.get(symbol, 0.0)) < 1e-9:
            positions.pop(symbol, None)
        last_prices[symbol] = price or last_prices.get(symbol, 0.0)
        equity = cash + sum(q * last_prices.get(sym, price if q else 0.0) for sym, q in positions.items())
        peak = max(peak, equity)
        cumulative = equity - base_equity
        return_pct = cumulative / base_equity if base_equity else 0.0
        drawdown = (peak - equity) / peak if peak else 0.0
        yield MetricsSeriesPoint(
            timestamp=trade.exec_ts or datetime.utcnow(),
            equity=round(equity, 2),
            cumulative_pnl=round(cumulative, 2),
            return_pct=round(return_pct, 6),
            drawdown_pct=round(drawdown, 6),
        )


def _sample_points(
    points: Sequence[MetricsSeriesPoint],
    limit: int,
    sample: str,
) -> list[MetricsSeriesPoint]:
    if len(points) <= limit:
        return list(points)
    if sample != "uniform" or limit < 3:
        step = max(1, math.ceil(len(points) / limit))
        return [points[i] for i in range(0, len(points), step)][:limit]
    step = (len(points) - 1) / (limit - 1)
    sampled: list[MetricsSeriesPoint] = []
    for i in range(limit):
        index = min(len(points) - 1, round(i * step))
        sampled.append(points[index])
    return sampled


def _generate_demo_points(base_equity: float, limit: int) -> Iterable[MetricsSeriesPoint]:
    now = datetime.utcnow()
    horizon = max(limit, 72)
    cumulative = 0.0
    peak_equity = base_equity
    for idx in range(horizon):
        t = now - timedelta(hours=(horizon - idx))
        drift = 0.0008 * math.sin(idx / 3.5) + 0.0004 * math.cos(idx / 5.1)
        shock = 0.0006 * math.sin(idx / 1.7)
        cumulative += drift + shock
        equity = base_equity * (1 + cumulative)
        peak_equity = max(peak_equity, equity)
        drawdown = (peak_equity - equity) / peak_equity if peak_equity else 0.0
        yield MetricsSeriesPoint(
            timestamp=t,
            equity=round(equity, 2),
            cumulative_pnl=round(equity - base_equity, 2),
            return_pct=round(cumulative, 6),
            drawdown_pct=round(drawdown, 6),
        )
