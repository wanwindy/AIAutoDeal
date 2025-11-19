"""
Adapter entry points.
"""

from .broker.alpaca import AlpacaClient
from .broker.base import BrokerClient, OrderState, OrderSubmission
from .broker.stub import PaperBrokerClient
from .market.polygon import PolygonClient
from .market.massive import MassiveClient
from .market.ccxt_feed import fetch_ohlcv_many as fetch_crypto_ohlcv_many
from .market.ccxt_feed import stream_ohlcv as stream_crypto_ohlcv

__all__ = [
    "AlpacaClient",
    "BrokerClient",
    "OrderState",
    "OrderSubmission",
    "PaperBrokerClient",
    "PolygonClient",
    "MassiveClient",
    "fetch_crypto_ohlcv_many",
    "stream_crypto_ohlcv",
]
