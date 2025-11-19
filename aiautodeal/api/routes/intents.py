"""
Intent endpoints for strategy agents to submit trading intents.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import OperationalError
from pydantic import BaseModel, Field, model_validator

from aiautodeal.events import SignalDirection, SignalIntent
from aiautodeal.execution.orchestrator import ExecutionOrchestrator
from aiautodeal.risk.engine import RiskDecisionResult, RiskEngine
from aiautodeal.services.container import get_execution_orchestrator, get_risk_engine

router = APIRouter()


class PlaceIntentRequest(BaseModel):
    model_id: str = Field(..., example="momentum_v1")
    account_id: uuid.UUID
    symbol: str = Field(..., example="AAPL")
    direction: SignalDirection
    # 支持做多/做空：正数用于 LONG，负数用于 SHORT，FLAT 时为 0
    target_quantity: float
    max_slippage_bps: int | None = Field(None, ge=0)

    @model_validator(mode="after")
    def _validate_sign(self) -> "PlaceIntentRequest":
        if self.direction == SignalDirection.LONG and self.target_quantity <= 0:
            raise ValueError("For LONG, target_quantity must be > 0")
        if self.direction == SignalDirection.SHORT and self.target_quantity >= 0:
            raise ValueError("For SHORT, target_quantity must be < 0")
        if self.direction == SignalDirection.FLAT and self.target_quantity != 0:
            raise ValueError("For FLAT, target_quantity must be 0")
        return self


class IntentResponse(BaseModel):
    intent_id: uuid.UUID | None
    status: str
    reason: str


def _build_intent(request: PlaceIntentRequest) -> SignalIntent:
    return SignalIntent(
        model_id=request.model_id,
        account_id=request.account_id,
        symbol=request.symbol,
        direction=request.direction,
        target_quantity=request.target_quantity,
        max_slippage_bps=request.max_slippage_bps or 10,
    )


@router.post("/place_order", response_model=IntentResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_intent(
    request: PlaceIntentRequest,
    risk_engine: RiskEngine = Depends(get_risk_engine),
    orchestrator: ExecutionOrchestrator = Depends(get_execution_orchestrator),
) -> IntentResponse:
    intent = _build_intent(request)
    try:
        risk_result: RiskDecisionResult = risk_engine.evaluate(intent)
    except OperationalError as db_exc:
        # Provide actionable message when DB is not reachable/misconfigured
        raise HTTPException(
            status_code=503,
            detail=f"Database unavailable: {db_exc.__class__.__name__}. Please run scripts/bootstrap_db.py and verify DATABASE_* env vars.",
        ) from db_exc

    if not risk_result.approved:
        return IntentResponse(intent_id=None, status="REJECTED", reason=risk_result.reason)

    try:
        execution_result = await orchestrator.process_intent(intent)
    except OperationalError as db_exc:
        raise HTTPException(
            status_code=503,
            detail=f"Database unavailable during execution: {db_exc.__class__.__name__}",
        ) from db_exc
    if not execution_result:
        raise HTTPException(status_code=500, detail="Failed to execute intent")

    return IntentResponse(intent_id=execution_result.order_id, status=execution_result.status, reason="ACCEPTED")
