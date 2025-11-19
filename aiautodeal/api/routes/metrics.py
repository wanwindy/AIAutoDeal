"""
Metrics and leaderboard endpoints.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from aiautodeal.monitoring.leaderboard import LeaderboardEntry, LeaderboardService
from aiautodeal.monitoring.time_series import MetricsSeries, build_equity_series

router = APIRouter()

_leaderboard_service = LeaderboardService()


@router.get("/leaderboard", response_model=list[LeaderboardEntry])
def get_leaderboard(
    window_hours: int = Query(72, ge=1, le=24 * 365),
    models: str | None = Query(
        default=None,
        description="Comma-separated model_ids to include (e.g., 'DeepSeek Chat V3.1,Qwen3 Max')",
    ),
) -> list[LeaderboardEntry]:
    window = timedelta(hours=window_hours)
    data = list(_leaderboard_service.build(window))
    if models:
        allow = {m.strip() for m in models.split(",") if m.strip()}
        if allow:
            data = [e for e in data if e.model_id in allow]
    return data


@router.get("/series", response_model=MetricsSeries)
def get_metrics_series(
    account_id: UUID | None = Query(default=None, description="Account to build the equity curve for."),
    limit: int = Query(240, ge=10, le=2000, description="Maximum number of points to return."),
    sample: Literal["uniform", "step"] = Query("uniform", description="Sampling strategy when downsampling."),
    since: datetime | None = Query(default=None, description="Earliest timestamp to include."),
    model_id: str | None = Query(default=None, description="Optional filter: only trades from this model_id."),
) -> MetricsSeries:
    try:
        return build_equity_series(account_id, limit=limit, sample=sample, since=since, model_id=model_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
