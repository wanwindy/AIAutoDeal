"""
CCXT-based crypto market data utilities for fetching and streaming OHLCV.

Notes:
- Uses REST polling via ccxt.async_support (no WebSocket dependency).
- Designed for lightweight, multi-symbol OHLCV retrieval suitable for near-real-time polling.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Callable, Iterable

logger = logging.getLogger(__name__)


@dataclass
class Bar:
    symbol: str
    timestamp: int  # ms
    open: float
    high: float
    low: float
    close: float
    volume: float


def _format_ohlcv(symbol: str, ohlcv: list[list[float | int]]) -> list[Bar]:
    bars: list[Bar] = []
    for row in ohlcv:
        # ccxt OHLCV: [ timestamp, open, high, low, close, volume ]
        ts, o, h, l, c, v = row
        bars.append(
            Bar(
                symbol=symbol,
                timestamp=int(ts),
                open=float(o),
                high=float(h),
                low=float(l),
                close=float(c),
                volume=float(v),
            )
        )
    return bars


async def fetch_ohlcv_many(
    exchange_id: str,
    symbols: Iterable[str],
    timeframe: str = "1m",
    limit: int = 100,
    options: dict[str, Any] | None = None,
) -> dict[str, list[Bar]]:
    """
    Fetch OHLCV for multiple symbols from a CCXT exchange.

    Returns a mapping of symbol -> list[Bar]. Symbols that fail will be omitted.
    """
    try:
        import ccxt.async_support as ccxt  # type: ignore
    except Exception as exc:  # pragma: no cover - optional dependency
        logger.error("CCXT is required for crypto OHLCV fetching: %s", exc)
        raise

    if not hasattr(ccxt, exchange_id):
        raise ValueError(f"Unknown exchange id: {exchange_id}")

    exchange_class = getattr(ccxt, exchange_id)
    cfg: dict[str, Any] = {"enableRateLimit": True, "options": options or {}}
    ex = exchange_class(cfg)

    async def _one(sym: str) -> tuple[str, list[Bar]] | None:
        try:
            rows = await ex.fetch_ohlcv(sym, timeframe=timeframe, limit=limit)
            return sym, _format_ohlcv(sym, rows)
        except Exception as e:  # pragma: no cover - network errors
            logger.warning("Failed to fetch OHLCV for %s on %s: %s", sym, exchange_id, e)
            return None

    try:
        tasks = [asyncio.create_task(_one(s)) for s in symbols]
        results = await asyncio.gather(*tasks)
        out: dict[str, list[Bar]] = {}
        for item in results:
            if item is None:
                continue
            sym, bars = item
            out[sym] = bars
        return out
    finally:
        try:
            await ex.close()
        except Exception:  # pragma: no cover - defensive
            pass


async def stream_ohlcv(
    exchange_id: str,
    symbols: list[str],
    timeframe: str = "1m",
    poll_interval_sec: float | None = None,
    handler: Callable[[Bar], None] | None = None,
    options: dict[str, Any] | None = None,
) -> None:
    """
    Naive streaming by polling latest OHLCV periodically and emitting new bars.

    - Uses per-symbol last timestamp to avoid duplicate emissions.
    - If handler is None, bars are logged at INFO level.
    - poll_interval_sec defaults to timeframe duration if not provided.
    """
    tf_to_sec = {
        "1m": 60,
        "3m": 180,
        "5m": 300,
        "15m": 900,
        "30m": 1800,
        "1h": 3600,
        "4h": 14400,
        "1d": 86400,
    }
    interval = poll_interval_sec or float(tf_to_sec.get(timeframe, 60))

    last_ts: dict[str, int] = {}
    while True:
        data = await fetch_ohlcv_many(
            exchange_id=exchange_id,
            symbols=symbols,
            timeframe=timeframe,
            limit=2,  # only need the latest bar(s)
            options=options,
        )
        for sym, bars in data.items():
            # emit only new bars
            for bar in bars[-2:]:
                if last_ts.get(sym, 0) < bar.timestamp:
                    if handler:
                        handler(bar)
                    else:
                        logger.info(
                            "BAR %s %s ts=%s O=%.4f H=%.4f L=%.4f C=%.4f V=%.6f",
                            exchange_id,
                            sym,
                            bar.timestamp,
                            bar.open,
                            bar.high,
                            bar.low,
                            bar.close,
                            bar.volume,
                        )
                    last_ts[sym] = bar.timestamp

        await asyncio.sleep(interval)

