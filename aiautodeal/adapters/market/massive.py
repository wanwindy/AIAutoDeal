"""
Massive.com (formerly Polygon.io) market data adapter.

Provides thin REST helpers to query last NBBO quote and last trade for equities.
Authentication typically uses a bearer API key. As a compatibility fallback,
the adapter can also append `apiKey` as a query parameter if bearer auth fails.
"""

from __future__ import annotations

import logging
from typing import Any
import os

import httpx

from aiautodeal.config import settings

logger = logging.getLogger(__name__)


class MassiveClient:
    def __init__(self, api_key: str | None = None, base_url: str | None = None) -> None:
        # Allow legacy POLYGON key env names if MASSIVE key not set
        self.api_key = (
            api_key
            or settings.market_data.massive_api_key
            or settings.market_data.polygon_api_key
            or os.getenv("MARKET_MASSIVE_API_KEY")
            or os.getenv("MARKET_POLYGON_API_KEY")
            or os.getenv("MARKETDATA_POLYGON_API_KEY")
        )
        if not self.api_key:
            raise ValueError("Massive API key required (set MARKET_MASSIVE_API_KEY)")
        self.base_url = (base_url or settings.market_data.massive_base_url).rstrip("/")
        self._http: httpx.AsyncClient | None = httpx.AsyncClient(base_url=self.base_url, timeout=10.0)

    async def _get_multi_auth(self, path: str) -> httpx.Response:
        """Try common auth patterns in order: Bearer, X-API-Key, query apiKey."""
        client = self._ensure_client()
        # 1) Bearer
        resp = await client.get(path, headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        })
        if resp.status_code not in (401, 403):
            return resp
        # 2) X-API-Key
        resp = await client.get(path, headers={
            "Accept": "application/json",
            "X-API-Key": self.api_key,
        })
        if resp.status_code not in (401, 403):
            return resp
        # 3) Query apiKey
        resp = await client.get(path, headers={"Accept": "application/json"}, params={"apiKey": self.api_key})
        return resp

    async def get_last_nbbo(self, symbol: str) -> dict[str, Any] | None:
        """
        Fetch last NBBO for an equity symbol.
        Tries bearer auth first, falls back to apiKey param on 401/403.
        """
        try:
            resp = await self._get_multi_auth(f"/v2/last/nbbo/{symbol}")
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            logger.warning("Massive NBBO request failed for %s: %s", symbol, exc)
            return None

    async def get_last_trade(self, symbol: str) -> dict[str, Any] | None:
        """
        Fetch last trade for an equity symbol as a fallback.
        """
        try:
            resp = await self._get_multi_auth(f"/v2/last/trade/{symbol}")
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            logger.warning("Massive last trade request failed for %s: %s", symbol, exc)
            return None

    async def get_last_crypto_trade(self, base: str, quote: str) -> dict[str, Any] | None:
        """
        Fetch last crypto trade (e.g., BTC/USD) via v1 endpoint.
        """
        path = f"/v1/last/crypto/{base}/{quote}"
        try:
            resp = await self._get_multi_auth(path)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            logger.warning("Massive last crypto trade failed for %s/%s: %s", base, quote, exc)
            return None

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()
            self._http = None

    async def __aenter__(self) -> "MassiveClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    def _ensure_client(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(base_url=self.base_url, timeout=10.0)
        return self._http
