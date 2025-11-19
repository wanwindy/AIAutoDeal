"""
Service helpers for exposing AI trader audit logs via the API.
"""

from __future__ import annotations

from datetime import datetime
from typing import Iterable
from uuid import UUID

from pydantic import BaseModel

from aiautodeal.db.session import get_session
from aiautodeal.models import AITraderLog


class AITraderLogOut(BaseModel):
    id: int
    trader_id: str
    model_id: str
    account_id: UUID | None
    symbol: str
    action: str
    message: str
    payload: dict
    created_at: datetime

    class Config:
        from_attributes = True


def list_ai_logs(
    *,
    model_id: str | None = None,
    trader_id: str | None = None,
    account_id: UUID | None = None,
    symbol: str | None = None,
    action: str | None = None,
    since: datetime | None = None,
    limit: int = 100,
) -> Iterable[AITraderLogOut]:
    with get_session() as session:
        query = session.query(AITraderLog).order_by(AITraderLog.created_at.desc())
        if model_id:
            query = query.filter(AITraderLog.model_id == model_id)
        if trader_id:
            query = query.filter(AITraderLog.trader_id == trader_id)
        if account_id:
            query = query.filter(AITraderLog.account_id == account_id)
        if symbol:
            query = query.filter(AITraderLog.symbol == symbol)
        if action:
            query = query.filter(AITraderLog.action == action)
        if since:
            query = query.filter(AITraderLog.created_at >= since)
        rows = query.limit(max(1, limit)).all()
        return [AITraderLogOut.model_validate(row) for row in rows]

