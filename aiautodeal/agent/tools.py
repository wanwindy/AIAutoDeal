"""
MCP-style tool implementations exposed to LLM agents.
"""

from __future__ import annotations

import uuid
from typing import Any

from aiautodeal.adapters import PolygonClient
from aiautodeal.config import settings
from aiautodeal.events import EventBus, SignalDirection, SignalIntent


class AgentTooling:
    def __init__(self, market_client: PolygonClient, event_bus: EventBus) -> None:
        self.market_client = market_client
        self.event_bus = event_bus

    async def get_quote(self, symbol: str) -> dict[str, Any]:
        return await self.market_client.get_latest_quote(symbol)

    async def submit_intent(
        self,
        model_id: str,
        account_id: uuid.UUID,
        symbol: str,
        side: str,
        quantity: float,
        max_slippage_bps: int | None = None,
    ) -> SignalIntent:
        direction = SignalDirection.LONG if side.lower() == "buy" else SignalDirection.SHORT
        intent = SignalIntent(
            model_id=model_id,
            account_id=account_id,
            symbol=symbol,
            direction=direction,
            target_quantity=quantity,
            max_slippage_bps=max_slippage_bps or settings.execution.default_max_slippage_bps,
            ttl_ms=settings.execution.default_ttl_ms,
        )
        self.event_bus.publish(settings.kafka.signal_topic, intent.model_dump())
        return intent
