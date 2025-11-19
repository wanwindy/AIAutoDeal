"""
Market data endpoints for OHLCV (crypto) using CCXT.
"""

from __future__ import annotations

import asyncio
from typing import Any

from pydantic import BaseModel

from fastapi import APIRouter, HTTPException, Query

from aiautodeal.adapters.market.ccxt_feed import fetch_ohlcv_many
from aiautodeal.adapters.market.massive import MassiveClient
import logging
import httpx

router = APIRouter()
log = logging.getLogger(__name__)


class PriceOut(BaseModel):
    symbol: str
    price: float | None


def _normalize_symbol(sym: str) -> str:
    # Trim whitespace/newlines and collapse internal spaces
    cleaned = (sym or "").replace("\r", "").replace("\n", "").replace(" ", "").strip()
    # Support Massive/Polygon crypto format like X:BTCUSD -> BTC/USD
    if cleaned.upper().startswith("X:") and len(cleaned) > 2:
        core = cleaned[2:]
        # naive split: BTCUSD -> BTC/USD (assume 3-letter quote USD/USDT)
        for q in ("USDT", "USD", "USDC"):
            if core.upper().endswith(q):
                base = core[:-len(q)]
                return f"{base}/{q}"
        return core
    return cleaned


def _to_binance_symbol(sym: str) -> str:
    """Convert symbols like BTC/USDT or X:BTCUSD to Binance spot symbol (e.g., BTCUSDT)."""
    s = _normalize_symbol(sym)
    if "/" in s:
        base, quote = s.split("/", 1)
    elif s.upper().startswith("X:"):
        core = s[2:]
        for q in ("USDT", "USD", "USDC"):
            if core.upper().endswith(q):
                base = core[:-len(q)]
                quote = q
                break
        else:
            return s.replace("/", "")
    else:
        return s.replace("/", "")

    # Map common quotes
    q_up = quote.upper()
    if q_up == "USD":
        q_up = "USDT"
    return f"{base}{q_up}"


async def _resolve_price(symbol: str, exchange: str) -> float | None:
    symbol = _normalize_symbol(symbol)
    exchange = (exchange or "binance").strip()
    massive_client: MassiveClient | None = None

    def _ensure_massive() -> MassiveClient:
        nonlocal massive_client
        if massive_client is None:
            massive_client = MassiveClient()
        return massive_client

    try:
        if "/" in symbol:
            # 1) CCXT ticker
            try:
                import ccxt.async_support as ccxt  # type: ignore

                if not hasattr(ccxt, exchange):
                    raise ValueError
                ex_class = getattr(ccxt, exchange)
                ex = ex_class({"enableRateLimit": True})
                try:
                    try:
                        await ex.load_markets()
                    except Exception:
                        pass
                    t = await ex.fetch_ticker(symbol)
                    bid = t.get("bid") or t.get("info", {}).get("bid")
                    ask = t.get("ask") or t.get("info", {}).get("ask")
                    last = t.get("last") or t.get("close")
                    if bid and ask:
                        return float((bid + ask) / 2.0)
                    if last is not None:
                        return float(last)
                finally:
                    try:
                        await ex.close()
                    except Exception:
                        pass
            except Exception:
                pass
            # 1.5) Binance free REST
            try:
                b_symbol = _to_binance_symbol(symbol)
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.get(
                        "https://api.binance.com/api/v3/ticker/price",
                        params={"symbol": b_symbol},
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        price_val = data.get("price")
                        if price_val is not None:
                            return float(price_val)
            except Exception:
                pass
            # 2) Massive crypto last trade
            try:
                base, quote = symbol.split("/", 1)
                m = _ensure_massive()
                j = await m.get_last_crypto_trade(base, quote)
                if j:
                    last = (j.get("last") or j.get("results") or {})
                    p = last.get("price") or last.get("p")
                    if p is not None:
                        return float(p)
                if quote.upper() == "USDT":
                    j2 = await m.get_last_crypto_trade(base, "USD")
                    last2 = (j2 or {}).get("last") or (j2 or {}).get("results") or {}
                    p2 = last2.get("price") or last2.get("p")
                    if p2 is not None:
                        return float(p2)
            except Exception:
                pass
            # 3) OHLCV last close
            try:
                data = await fetch_ohlcv_many(
                    exchange_id=exchange, symbols=[symbol], timeframe="1m", limit=1
                )
                bars = data.get(symbol) or []
                if bars:
                    return float(bars[-1].close)
            except Exception:
                pass
            return None

        # Equities
        try:
            client = _ensure_massive()
            nbbo = await client.get_last_nbbo(symbol)
            res = (nbbo or {}).get("results") or {}
            bid = res.get("bid") or {}
            ask = res.get("ask") or {}
            b = bid.get("price") or bid.get("p")
            a = ask.get("price") or ask.get("p")
            if b and a:
                return float((b + a) / 2.0)
            trade = await client.get_last_trade(symbol)
            tres = (trade or {}).get("results") or {}
            lp = tres.get("price") or tres.get("p")
            if lp is not None:
                return float(lp)
        except Exception:
            pass
        return None
    finally:
        if massive_client is not None:
            await massive_client.close()


@router.get("/ohlcv")
async def get_ohlcv(
    exchange: str = Query("binance", description="CCXT exchange id, e.g., binance, okx, bybit"),
    symbols: str = Query(
        ...,
        description="Comma-separated symbols, e.g., BTC/USDT,ETH/USDT",
        examples=["BTC/USDT,ETH/USDT"],
    ),
    timeframe: str = Query("1m", description="Timeframe: 1m, 5m, 15m, 1h, 4h, 1d"),
    limit: int = Query(100, ge=1, le=1000, description="Number of candles to fetch per symbol"),
) -> dict[str, Any]:
    """
    Fetch OHLCV (K-line) for multiple crypto symbols from a CCXT exchange.

    Returns mapping of symbol -> list of bars with fields:
    {timestamp, open, high, low, close, volume}.
    """
    syms = [s.strip() for s in symbols.split(",") if s.strip()]
    if not syms:
        raise HTTPException(status_code=400, detail="No symbols provided")

    try:
        data = await fetch_ohlcv_many(exchange_id=exchange, symbols=syms, timeframe=timeframe, limit=limit)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve)) from ve
    except Exception as exc:
        # Likely network or dependency error (e.g., ccxt not installed)
        raise HTTPException(status_code=503, detail=f"Failed to fetch OHLCV: {exc}") from exc

    # Normalize dataclasses to primitives
    out: dict[str, Any] = {}
    for sym, bars in data.items():
        out[sym] = [
            {
                "symbol": b.symbol,
                "timestamp": b.timestamp,
                "open": b.open,
                "high": b.high,
                "low": b.low,
                "close": b.close,
                "volume": b.volume,
            }
            for b in bars
        ]
    return out


@router.get("/price", response_model=PriceOut)
async def get_price(
    symbol: str = Query(..., description="Symbol, e.g., BTC/USDT or AAPL"),
    exchange: str = Query("binance", description="CCXT exchange id for crypto fallback"),
) -> PriceOut:
    price = await _resolve_price(symbol, exchange)
    if price is None:
        raise HTTPException(status_code=404, detail=f"Price unavailable for {symbol}")
    return PriceOut(symbol=symbol, price=price)


@router.get("/prices")
async def get_prices(
    symbols: str = Query(..., description="Comma-separated symbols, e.g., BTC/USDT,ETH/USDT"),
    exchange: str = Query("binance", description="CCXT exchange id for crypto fallback"),
) -> dict[str, float | None]:
    syms = [s for s in (_normalize_symbol(x) for x in symbols.split(",")) if s]
    results: dict[str, float | None] = {}
    tasks = [asyncio.create_task(_resolve_price(s, exchange)) for s in syms]
    resolved = await asyncio.gather(*tasks)
    for s, p in zip(syms, resolved):
        results[s] = p
    return results
