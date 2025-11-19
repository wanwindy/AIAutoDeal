"""
AI trader related endpoints (logs, status, etc.).
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Query

from aiautodeal.services import AITraderLogOut, list_ai_logs

router = APIRouter()


@router.get("/logs", response_model=list[AITraderLogOut])
def get_ai_logs(
    model_id: str | None = Query(default=None, description="Filter by model id."),
    trader_id: str | None = Query(default=None, description="Filter by trader profile id."),
    account_id: UUID | None = Query(default=None, description="Filter by account id."),
    symbol: str | None = Query(default=None, description="Restrict to a specific symbol."),
    action: str | None = Query(default=None, description="Filter by log action label."),
    since: datetime | None = Query(default=None, description="Return logs created after this timestamp."),
    limit: int = Query(100, ge=1, le=500, description="Number of log entries to return."),
) -> list[AITraderLogOut]:
    return list(
        list_ai_logs(
            model_id=model_id,
            trader_id=trader_id,
            account_id=account_id,
            symbol=symbol,
            action=action,
            since=since,
            limit=limit,
        )
    )

