"""
Abstract broker client interface.
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel


class OrderSubmission(BaseModel):
    symbol: str
    side: str
    quantity: float
    order_type: str = "market"
    limit_price: float | None = None
    time_in_force: str = "day"
    intent_id: uuid.UUID | None = None


class OrderState(BaseModel):
    order_id: uuid.UUID
    broker_order_id: str
    status: str
    filled_qty: float
    avg_fill_price: float | None = None
    raw: dict[str, Any]


class BrokerClient(ABC):
    @abstractmethod
    async def submit_order(self, account_id: uuid.UUID, order: OrderSubmission) -> OrderState:
        """
        Submit an order to the broker.
        """

    @abstractmethod
    async def cancel_order(self, account_id: uuid.UUID, broker_order_id: str) -> None:
        """
        Cancel an existing order by broker order id.
        """

    @abstractmethod
    async def get_positions(self, account_id: uuid.UUID) -> list[dict[str, Any]]:
        """
        Fetch open positions for the account.
        """

    @abstractmethod
    async def get_account(self, account_id: uuid.UUID) -> dict[str, Any]:
        """
        Retrieve broker account summary (equity, buying power, etc.).
        """
