"""
Alpaca broker adapter supporting paper and live trading.
"""

from __future__ import annotations

import logging
import uuid

import httpx
from pydantic import BaseModel

from aiautodeal.adapters.broker.base import BrokerClient, OrderState, OrderSubmission
from aiautodeal.config import settings

logger = logging.getLogger(__name__)


class AlpacaCredentials(BaseModel):
    api_key: str
    secret_key: str


class AlpacaClient(BrokerClient):
    def __init__(self, credentials: AlpacaCredentials | None = None) -> None:
        creds = credentials or AlpacaCredentials(
            api_key=settings.brokers.alpaca_api_key or "",
            secret_key=settings.brokers.alpaca_secret_key or "",
        )
        if not creds.api_key or not creds.secret_key:
            raise ValueError("Alpaca credentials are required")

        self._client = httpx.AsyncClient(
            base_url=settings.brokers.alpaca_base_url,
            headers={
                "APCA-API-KEY-ID": creds.api_key,
                "APCA-API-SECRET-KEY": creds.secret_key,
            },
            timeout=10.0,
        )

    async def submit_order(self, account_id: uuid.UUID, order: OrderSubmission) -> OrderState:
        payload = {
            "symbol": order.symbol,
            "qty": order.quantity,
            "side": order.side.lower(),
            "type": order.order_type.lower(),
            "time_in_force": order.time_in_force.lower(),
        }
        if order.limit_price:
            payload["limit_price"] = order.limit_price
        if order.intent_id:
            payload["client_order_id"] = str(order.intent_id)

        logger.info("Submitting Alpaca order payload=%s", payload)
        response = await self._client.post("/v2/orders", json=payload)
        response.raise_for_status()
        data = response.json()
        return OrderState(
            order_id=uuid.uuid4(),
            broker_order_id=data["id"],
            status=data["status"].upper(),
            filled_qty=float(data.get("filled_qty", 0.0)),
            avg_fill_price=float(data.get("filled_avg_price") or 0.0) or None,
            raw=data,
        )

    async def cancel_order(self, account_id: uuid.UUID, broker_order_id: str) -> None:
        logger.info("Cancelling Alpaca order broker_order_id=%s", broker_order_id)
        response = await self._client.delete(f"/v2/orders/{broker_order_id}")
        response.raise_for_status()

    async def get_positions(self, account_id: uuid.UUID) -> list[dict[str, str]]:
        response = await self._client.get("/v2/positions")
        response.raise_for_status()
        return response.json()

    async def get_account(self, account_id: uuid.UUID) -> dict[str, str]:
        response = await self._client.get("/v2/account")
        response.raise_for_status()
        return response.json()

    async def close(self) -> None:
        await self._client.aclose()
