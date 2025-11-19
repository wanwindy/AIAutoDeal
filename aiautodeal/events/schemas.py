"""
Event schemas shared across services.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SignalDirection(str, Enum):
    LONG = "LONG"
    SHORT = "SHORT"
    FLAT = "FLAT"


class SignalIntent(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    model_id: str
    account_id: uuid.UUID
    symbol: str
    direction: SignalDirection
    target_quantity: float = Field(..., description="Target quantity (positive for increase, negative for decrease)")
    max_slippage_bps: int = 10
    ttl_ms: int = 30_000
    features: dict[str, float] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class RiskDecisionEvent(BaseModel):
    intent_id: uuid.UUID
    approved: bool
    reason: str
    risk_limits: dict[str, float]
    created_at: datetime = Field(default_factory=datetime.utcnow)


class OrderEvent(BaseModel):
    order_id: uuid.UUID
    account_id: uuid.UUID
    model_id: str
    symbol: str
    side: str
    order_type: str
    quantity: float
    limit_price: float | None = None
    status: str
    broker_order_id: str | None = None
    intent_id: uuid.UUID | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
