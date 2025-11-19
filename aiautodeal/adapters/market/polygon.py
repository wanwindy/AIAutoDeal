"""
Polygon.io market data adapter.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable

import httpx
import websockets

from aiautodeal.config import settings

logger = logging.getLogger(__name__)


class PolygonClient:
    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or settings.market_data.polygon_api_key
        if not self.api_key:
            raise ValueError("Polygon API key required")
        self._http = httpx.AsyncClient(base_url=settings.market_data.polygon_base_url, timeout=10.0)

    async def get_latest_quote(self, symbol: str) -> dict[str, float]:
        response = await self._http.get(f"/v2/last/nbbo/{symbol}", params={"apiKey": self.api_key})
        response.raise_for_status()
        return response.json()

    async def stream_bars(self, symbols: list[str], handler: Callable[[dict[str, float]], None]) -> None:
        """
        Subscribe to real-time aggregates and invoke handler per message.
        """
        stream_url = f"{settings.market_data.polygon_stream_url}?apiKey={self.api_key}"
        async for message in _websocket_iter(stream_url):
            payload = json.loads(message)
            for event in payload:
                if event.get("ev") == "A" and event.get("sym") in symbols:
                    handler(event)

    async def close(self) -> None:
        await self._http.aclose()


async def _websocket_iter(url: str) -> AsyncIterator[str]:
    async with websockets.connect(url) as ws:
        await ws.send(json.dumps({"action": "auth", "params": settings.market_data.polygon_api_key}))
        await ws.send(json.dumps({"action": "subscribe", "params": "XA.*"}))
        while True:
            try:
                message = await ws.recv()
                yield message
            except websockets.ConnectionClosed:
                logger.warning("Polygon stream closed. Reconnecting in 5 seconds.")
                await asyncio.sleep(5)
                async for msg in _websocket_iter(url):
                    yield msg
                break
