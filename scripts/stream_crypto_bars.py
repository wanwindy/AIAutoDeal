#!/usr/bin/env python3
"""
Stream crypto OHLCV (K-line) for multiple symbols via CCXT polling.

Usage:
  poetry run python scripts/stream_crypto_bars.py --exchange binance --symbols BTC/USDT,ETH/USDT --timeframe 1m

Notes:
  - Requires `ccxt` installed (poetry add ccxt)
  - Designed for demo/dev; for high-frequency use CCXT Pro/WebSocket.
"""

from __future__ import annotations

import argparse
import asyncio
import logging

from aiautodeal.adapters.market.ccxt_feed import Bar, stream_ohlcv


def main() -> None:
    parser = argparse.ArgumentParser(description="Stream crypto OHLCV using CCXT polling")
    parser.add_argument("--exchange", default="binance", help="Exchange id, e.g., binance, okx, bybit")
    parser.add_argument(
        "--symbols",
        required=True,
        help="Comma-separated symbols, e.g., BTC/USDT,ETH/USDT",
    )
    parser.add_argument("--timeframe", default="1m", help="Timeframe: 1m,5m,15m,1h,4h,1d")
    parser.add_argument("--interval", type=float, default=0.0, help="Polling interval seconds (default=derived from timeframe)")
    args = parser.parse_args()

    syms = [s.strip() for s in args.symbols.split(",") if s.strip()]
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    def on_bar(bar: Bar) -> None:
        print(
            f"{args.exchange} {bar.symbol} ts={bar.timestamp} O={bar.open:.4f} H={bar.high:.4f} L={bar.low:.4f} C={bar.close:.4f} V={bar.volume:.6f}"
        )

    asyncio.run(
        stream_ohlcv(
            exchange_id=args.exchange,
            symbols=syms,
            timeframe=args.timeframe,
            poll_interval_sec=args.interval if args.interval > 0 else None,
            handler=on_bar,
        )
    )


if __name__ == "__main__":
    main()

