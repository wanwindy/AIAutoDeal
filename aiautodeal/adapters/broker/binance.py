"""
Binance 交易所适配器

支持 Binance 现货和期货交易，基于 CCXT 统一接口实现。
包含 Binance 特有的配置和优化。
"""

from __future__ import annotations

import logging
import uuid

from aiautodeal.adapters.broker.ccxt_base import CCXTClient
from aiautodeal.config import settings

logger = logging.getLogger(__name__)


class BinanceClient(CCXTClient):
    """
    Binance 交易所客户端

    支持功能：
    - 现货交易（SPOT）
    - U本位合约（USDⓈ-M Futures）
    - 币本位合约（COIN-M Futures）
    - 测试网支持
    """

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        testnet: bool = False,
        market_type: str = "spot",
    ) -> None:
        """
        初始化 Binance 客户端

        Args:
            api_key: API Key（从配置文件读取）
            api_secret: API Secret（从配置文件读取）
            testnet: 是否使用测试网（默认 False）
            market_type: 市场类型
                - 'spot': 现货（默认）
                - 'future': U本位合约
                - 'delivery': 币本位合约
        """
        # 从配置文件读取凭证
        api_key = api_key or settings.brokers.binance_api_key
        api_secret = api_secret or settings.brokers.binance_secret_key

        if not api_key or not api_secret:
            raise ValueError("Binance API credentials are required")

        # Binance 特定选项
        options = {
            "defaultType": market_type,  # spot, future, delivery
            "adjustForTimeDifference": True,  # 自动调整时间差
            "recvWindow": 10000,  # API 请求时间窗口（毫秒）
        }

        super().__init__(
            exchange_id="binance",
            api_key=api_key,
            api_secret=api_secret,
            testnet=testnet,
            options=options,
        )

        self.market_type = market_type
        logger.info(f"Binance client initialized, market_type={market_type}, testnet={testnet}")

    async def cancel_order(self, account_id: uuid.UUID, broker_order_id: str) -> None:
        """
        取消订单（Binance 需要 symbol，这里重写以处理）

        Args:
            account_id: 账户 ID（未使用）
            broker_order_id: 订单 ID

        Note:
            Binance 取消订单需要 symbol，如果没有存储需要查询订单
        """
        try:
            # 尝试获取订单信息以获得 symbol
            # 这里简化处理，实际项目中应从数据库读取
            logger.warning(
                f"Cancelling Binance order {broker_order_id} without symbol. "
                "Consider storing symbol in database for better performance."
            )

            # 调用父类方法（可能失败）
            await super().cancel_order(account_id, broker_order_id)

        except Exception as e:
            logger.error(f"Error cancelling Binance order {broker_order_id}: {e}")
            raise


class BinanceFuturesClient(BinanceClient):
    """
    Binance U本位合约客户端

    提供期货特有功能：
    - 杠杆设置
    - 持仓模式（单向/双向）
    - 止损止盈
    """

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        testnet: bool = False,
    ) -> None:
        """
        初始化 Binance 期货客户端

        Args:
            api_key: API Key
            api_secret: API Secret
            testnet: 是否使用测试网
        """
        super().__init__(
            api_key=api_key,
            api_secret=api_secret,
            testnet=testnet,
            market_type="future",
        )

    async def set_leverage(self, symbol: str, leverage: int) -> None:
        """
        设置杠杆倍数

        Args:
            symbol: 交易对（如 'BTC/USDT'）
            leverage: 杠杆倍数（1-125）

        Raises:
            ValueError: 杠杆倍数超出范围
        """
        if leverage < 1 or leverage > 125:
            raise ValueError("Binance leverage must be between 1 and 125")

        try:
            symbol_normalized = self._normalize_symbol(symbol)
            await self.exchange.set_leverage(leverage, symbol_normalized)
            logger.info(f"Binance futures leverage set to {leverage}x for {symbol}")
        except Exception as e:
            logger.error(f"Error setting leverage: {e}")
            raise

    async def set_margin_mode(self, symbol: str, margin_mode: str) -> None:
        """
        设置保证金模式

        Args:
            symbol: 交易对
            margin_mode: 保证金模式
                - 'cross': 全仓
                - 'isolated': 逐仓

        Raises:
            ValueError: 无效的保证金模式
        """
        if margin_mode not in ["cross", "isolated"]:
            raise ValueError("Margin mode must be 'cross' or 'isolated'")

        try:
            symbol_normalized = self._normalize_symbol(symbol)
            await self.exchange.set_margin_mode(margin_mode, symbol_normalized)
            logger.info(f"Binance futures margin mode set to {margin_mode} for {symbol}")
        except Exception as e:
            logger.error(f"Error setting margin mode: {e}")
            raise
