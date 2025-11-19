"""
CCXT 通用交易所适配器基类

支持 CCXT 库中所有交易所的统一接口，包括：
- Binance, OKX, Bybit, Gate.io, Huobi 等主流交易所
- 现货、期货、期权等多种交易类型
- 统一的订单管理、持仓查询、资产查询接口
"""

from __future__ import annotations

import logging
import uuid
from typing import Any
import os

import ccxt.async_support as ccxt
from tenacity import retry, stop_after_attempt, wait_exponential

from aiautodeal.adapters.broker.base import BrokerClient, OrderState, OrderSubmission
from aiautodeal.config import settings

logger = logging.getLogger(__name__)


class CCXTClient(BrokerClient):
    """
    CCXT 通用交易所客户端适配器

    支持 CCXT 库中的所有交易所（100+ 家），通过统一接口实现：
    - 订单提交和取消
    - 持仓查询
    - 账户信息查询
    - 自动重试机制
    - 错误处理和日志记录
    """

    def __init__(
        self,
        exchange_id: str,
        api_key: str | None = None,
        api_secret: str | None = None,
        password: str | None = None,
        testnet: bool = False,
        options: dict[str, Any] | None = None,
    ) -> None:
        """
        初始化 CCXT 交易所客户端

        Args:
            exchange_id: 交易所 ID（如 'binance', 'okx', 'bybit'）
            api_key: API Key
            api_secret: API Secret
            password: API 密码（部分交易所需要，如 OKX）
            testnet: 是否使用测试网（默认 False）
            options: 额外配置选项，例如 {'defaultType': 'spot'} 切换现货/合约
        """
        if not hasattr(ccxt, exchange_id):
            raise ValueError(
                f"Unsupported exchange: {exchange_id}. "
                f"Supported exchanges: {', '.join(ccxt.exchanges)}"
            )

        # 构建交易所配置
        config: dict[str, Any] = {
            "apiKey": api_key,
            "secret": api_secret,
            "enableRateLimit": True,  # 自动限速
            "timeout": 60000,  # 增加超时时间到60秒
            "options": options or {},
        }

        # 为OKX特别配置，添加调试信息
        if exchange_id == "okx":
            config["rateLimit"] = 100  # OKX的限速要求
            config["retries"] = 3

        # 部分交易所需要 password（如 OKX）
        if password:
            config["password"] = password

        # 测试网配置
        if testnet:
            config["options"]["sandboxMode"] = True

        # 创建交易所实例前处理代理设置
        try:
            https_proxy = os.getenv("HTTPS_PROXY") or os.getenv("https_proxy")
            http_proxy = os.getenv("HTTP_PROXY") or os.getenv("http_proxy")

            # CCXT async 使用 aiohttp；代理优先策略：
            # 1) 如果设置了环境变量代理，启用 aiohttp_trust_env（aiohttp 会自动读取）
            # 2) 否则使用项目内置的默认代理，并显式设置 aiohttp_proxy
            if https_proxy or http_proxy:
                config["aiohttp_trust_env"] = True
                # 仍然保留同步客户端的 proxies 兼容（如果后续切换到同步实现）
                proxies_sync = {}
                if https_proxy:
                    proxies_sync["https"] = https_proxy
                if http_proxy:
                    proxies_sync["http"] = http_proxy
                if proxies_sync:
                    config["proxies"] = proxies_sync
                logger.info(f"Using environment proxy: https={https_proxy}, http={http_proxy}")
            else:
                # 默认代理设置（本地常见代理端口）
                default_proxy = "http://127.0.0.1:10808"
                config["proxies"] = {"http": default_proxy, "https": default_proxy}
                # 关键：为 aiohttp 显式设置代理，async 版本不会使用 'proxies' 字段
                config["aiohttp_proxy"] = default_proxy
                logger.info(f"Using default proxy for aiohttp: {default_proxy}")
        except Exception as e:
            logger.warning(f"Failed to configure proxy: {e}")

        # 创建交易所实例
        exchange_class = getattr(ccxt, exchange_id)
        self.exchange: ccxt.Exchange = exchange_class(config)
        # 正式启用沙盒模式（OKX 模拟盘、部分交易所测试网）
        if testnet:
            try:
                # Python 版 CCXT 使用下划线命名
                self.exchange.set_sandbox_mode(True)
                logger.info(f"Sandbox mode enabled for {exchange_id}")
            except Exception as e:
                logger.warning(f"Failed to enable sandbox mode for {exchange_id}: {e}")
        # OKX 模拟盘请求头，进一步确保模拟环境
        if testnet and exchange_id == "okx":
            try:
                current_headers = getattr(self.exchange, "headers", {}) or {}
                self.exchange.headers = {**current_headers, "x-simulated-trading": "1"}
                logger.info("OKX simulated trading header enabled (x-simulated-trading=1)")
            except Exception as e:
                logger.warning(f"Failed to set OKX simulated header: {e}")

        self.exchange_id = exchange_id

        logger.info(
            f"Initialized CCXT {exchange_id} client, "
            f"testnet={testnet}, options={options}"
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
    )
    async def submit_order(
        self, account_id: uuid.UUID, order: OrderSubmission
    ) -> OrderState:
        """
        提交订单到交易所

        Args:
            account_id: 账户 ID（CCXT 不需要，仅为接口兼容）
            order: 订单提交参数

        Returns:
            OrderState: 订单状态

        Raises:
            ccxt.InsufficientFunds: 余额不足
            ccxt.InvalidOrder: 订单参数错误
            ccxt.NetworkError: 网络错误
        """
        try:
            # CCXT 统一订单参数
            # symbol: 交易对（如 'BTC/USDT'）
            # type: 订单类型（'market', 'limit'）
            # side: 买卖方向（'buy', 'sell'）
            # amount: 数量
            # price: 价格（限价单需要）
            # params: 额外参数（如 timeInForce, postOnly 等）

            symbol = self._normalize_symbol(order.symbol)
            order_type = order.order_type.lower()
            side = order.side.lower()
            amount = order.quantity
            price = order.limit_price

            # 构建额外参数
            params: dict[str, Any] = {}
            if order.intent_id:
                params["clientOrderId"] = str(order.intent_id)

            # 时间有效期转换
            if order.time_in_force:
                tif_mapping = {
                    "day": "GTC",  # Good Till Cancel
                    "gtc": "GTC",
                    "ioc": "IOC",  # Immediate Or Cancel
                    "fok": "FOK",  # Fill Or Kill
                }
                tif = tif_mapping.get(order.time_in_force.lower(), "GTC")
                params["timeInForce"] = tif

            logger.info(
                f"Submitting {self.exchange_id} order: "
                f"{side} {amount} {symbol} @ {order_type}"
                + (f" price={price}" if price else "")
            )

            # 调用 CCXT 统一 API
            result = await self.exchange.create_order(
                symbol=symbol,
                type=order_type,
                side=side,
                amount=amount,
                price=price,
                params=params,
            )

            logger.info(f"Order submitted: {result['id']}, status={result['status']}")

            # 转换为标准 OrderState
            return OrderState(
                order_id=uuid.uuid4(),
                broker_order_id=result["id"],
                status=self._normalize_status(result["status"]),
                filled_qty=float(result.get("filled", 0)),
                avg_fill_price=float(result.get("average") or 0) or None,
                raw=result,
            )

        except ccxt.InsufficientFunds as e:
            logger.error(f"Insufficient funds: {e}")
            raise
        except ccxt.InvalidOrder as e:
            logger.error(f"Invalid order: {e}")
            raise
        except ccxt.NetworkError as e:
            logger.error(f"Network error: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error submitting order: {e}")
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
    )
    async def cancel_order(self, account_id: uuid.UUID, broker_order_id: str) -> None:
        """
        取消订单

        Args:
            account_id: 账户 ID（未使用）
            broker_order_id: 交易所订单 ID

        Raises:
            ccxt.OrderNotFound: 订单不存在
            ccxt.NetworkError: 网络错误
        """
        try:
            logger.info(f"Cancelling {self.exchange_id} order: {broker_order_id}")
            # CCXT 取消订单需要 symbol，如果没有存储需要从订单查询
            # 这里简化处理，假设子类会重写此方法或提供 symbol
            await self.exchange.cancel_order(broker_order_id)
            logger.info(f"Order {broker_order_id} cancelled successfully")

        except ccxt.OrderNotFound as e:
            logger.warning(f"Order not found: {broker_order_id}, error={e}")
            # 订单不存在可能是已成交或已取消，不抛出异常
        except Exception as e:
            logger.error(f"Error cancelling order {broker_order_id}: {e}")
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
    )
    async def get_positions(self, account_id: uuid.UUID) -> list[dict[str, Any]]:
        """
        查询持仓

        Args:
            account_id: 账户 ID（未使用）

        Returns:
            持仓列表，每个持仓包含：
            - symbol: 交易对
            - side: 方向（long/short）
            - contracts: 合约数量
            - contractSize: 合约面值
            - unrealizedPnl: 未实现盈亏
            - percentage: 收益率

        Note:
            现货账户返回余额，期货账户返回持仓
        """
        try:
            logger.info(f"Fetching {self.exchange_id} positions")

            # CCXT 的 fetch_positions 仅支持期货
            # 现货需要使用 fetch_balance
            if self.exchange.has.get("fetchPositions"):
                positions = await self.exchange.fetch_positions()
                return [self._format_position(pos) for pos in positions if pos["contracts"] > 0]
            else:
                # 现货：返回非零余额
                balance = await self.exchange.fetch_balance()
                positions = []
                for currency, amounts in balance["total"].items():
                    if amounts and amounts > 0:
                        positions.append({
                            "symbol": currency,
                            "side": "long",
                            "quantity": str(amounts),
                            "available": str(balance["free"].get(currency, 0)),
                            "locked": str(balance["used"].get(currency, 0)),
                        })
                return positions

        except Exception as e:
            logger.error(f"Error fetching positions: {e}")
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
    )
    async def get_account(self, account_id: uuid.UUID) -> dict[str, Any]:
        """
        查询账户信息

        Args:
            account_id: 账户 ID（未使用）

        Returns:
            账户信息，包含：
            - equity: 总权益
            - cash: 可用现金
            - margin_used: 已用保证金
            - buying_power: 购买力
        """
        try:
            logger.info(f"Fetching {self.exchange_id} account info")

            # 优先走 OKX 专用路径，避免部分环境下 public/markets 预加载导致的超时
            if self.exchange_id == "okx":
                try:
                    return await self._get_okx_account_info_via_ccxt()
                except Exception as okx_e:
                    logger.warning(f"OKX direct balance endpoint failed, fallback to fetch_balance: {okx_e}")
            
            balance = await self.exchange.fetch_balance()

            # 构建统一账户信息
            account_info = {
                "exchange": self.exchange_id,
                "timestamp": balance.get("timestamp"),
            }

            # 现货账户
            if "total" in balance:
                total_value = sum(
                    balance["total"].get(currency, 0) * 1.0  # 需要获取价格转换为 USD
                    for currency in balance["total"]
                )
                account_info.update({
                    "equity": str(total_value),
                    "cash": str(balance.get("free", {}).get("USDT", 0)),
                    "balances": balance["total"],
                })

            # 期货账户
            if "info" in balance and isinstance(balance["info"], dict):
                info = balance["info"]
                # 不同交易所字段不同，这里提供 Binance 示例
                account_info.update({
                    "equity": str(info.get("totalWalletBalance", 0)),
                    "cash": str(info.get("availableBalance", 0)),
                    "margin_used": str(info.get("totalInitialMargin", 0)),
                    "unrealized_pnl": str(info.get("totalUnrealizedProfit", 0)),
                })

            return account_info

        except Exception as e:
            logger.error(f"Error fetching account info: {e}")
            raise

    async def close(self) -> None:
        """关闭交易所连接"""
        try:
            await self.exchange.close()
            logger.info(f"{self.exchange_id} connection closed")
        except Exception as e:
            logger.error(f"Error closing {self.exchange_id} connection: {e}")

    async def _get_okx_account_info(self) -> dict[str, Any]:
        """
        OKX专用账户信息获取方法

        使用OKX API直接获取账户余额，避免CCXT的fetch_balance问题
        """
        try:
            logger.info("Fetching OKX account info using direct API call")

            # 使用OKX的账户余额接口
            url = "/api/v5/account/balance"  # 相对路径，使用CCXT的基础URL
            timestamp = str(int(self.exchange.milliseconds()))

            # 使用CCXT的签名方法
            path = url
            method = "GET"
            body = ""

            # 构建签名所需的参数
            if hasattr(self.exchange, 'password'):
                passphrase = self.exchange.password
            else:
                passphrase = ""

            # 获取签名（CCXT的sign方法会处理完整URL）
            full_url = f"{self.exchange.urls['api']}{url}"
            signature = self.exchange.sign(full_url, method, self.exchange.secret, body, passphrase)

            headers = {
                "Content-Type": "application/json",
                "OK-ACCESS-KEY": self.exchange.apiKey,
                "OK-ACCESS-SIGN": signature,
                "OK-ACCESS-TIMESTAMP": timestamp,
                "OK-ACCESS-PASSPHRASE": passphrase
            }

            # 使用httpx直接调用，避免CCXT内部问题
            import httpx
            full_url = f"{self.exchange.urls['api']}{url}"
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(full_url, headers=headers)
                data = response.json()

            if data.get("code") != "0":
                raise Exception(f"OKX API error: {data.get('msg', 'Unknown error')}")

            # 处理响应数据
            result = data["data"][0]  # OKX返回的数据在data[0]中

            # 构建账户信息
            account_info = {
                "exchange": "okx",
                "timestamp": result.get("ts"),
                "equity": "0",
                "cash": "0",
                "balances": {},
            }

            # 处理币种信息
            for currency in result.get("details", []):
                currency_code = currency["ccy"]
                balance = {
                    "available": currency.get("availBal", "0"),
                    "frozen": currency.get("frozenBal", "0"),
                    "equity": currency.get("eq", "0"),
                }
                account_info["balances"][currency_code] = balance

                # 计算总权益（简化处理，假设都是USDT）
                if currency_code == "USDT":
                    account_info["equity"] = balance["equity"]
                    account_info["cash"] = balance["available"]

            logger.info(f"OKX account info fetched successfully: equity={account_info['equity']}, cash={account_info['cash']}")

            return account_info

        except Exception as e:
            logger.error(f"Error fetching OKX account info: {e}")
            # 如果直接API失败，回退到CCXT方法
            logger.info("Falling back to CCXT fetch_balance method")
            try:
                balance = await self.exchange.fetch_balance()
                return {
                    "exchange": "okx",
                    "timestamp": balance.get("timestamp"),
                    "equity": str(balance.get("total", {}).get("USDT", 0)),
                    "cash": str(balance.get("free", {}).get("USDT", 0)),
                    "balances": balance.get("total", {}),
                }
            except Exception as fallback_error:
                logger.error(f"Fallback CCXT method also failed: {fallback_error}")
                raise e

    async def _get_okx_account_info_via_ccxt(self) -> dict[str, Any]:
        """
        通过 CCXT 暴露的 OKX 私有端点直接获取账户余额，避免 markets 预加载。

        Returns:
            标准化账户信息字典
        """
        # 一些 ccxt 版本方法名大小写不同，尽量兼容
        method_names = [
            "privateGetAccountBalance",
            "private_get_account_balance",
            "privateGetAccountBillsBalance",
        ]
        for name in method_names:
            method = getattr(self.exchange, name, None)
            if callable(method):
                break
        else:
            # 如果没有找到专用方法，回退到常规 fetch_balance
            return await self.exchange.fetch_balance()

        resp = await method({})  # type: ignore[misc]
        # 期望结构：{"code":"0","data":[{"details":[{"ccy":"USDT",...}],"ts":"..."}]}
        data = resp.get("data") or []
        if not data:
            return {"exchange": "okx", "timestamp": None, "equity": "0", "cash": "0", "balances": {}}
        account = data[0]
        details = account.get("details") or []

        balances: dict[str, dict[str, str]] = {}
        equity = cash = "0"
        for item in details:
            ccy = item.get("ccy")
            if not ccy:
                continue
            bal = {
                "available": str(item.get("availBal", "0")),
                "frozen": str(item.get("frozenBal", "0")),
                "equity": str(item.get("eq", "0")),
            }
            balances[ccy] = bal
            if ccy == "USDT":
                equity = bal["equity"]
                cash = bal["available"]

        return {
            "exchange": "okx",
            "timestamp": account.get("ts"),
            "equity": equity,
            "cash": cash,
            "balances": balances,
        }

    def _normalize_symbol(self, symbol: str) -> str:
        """
        标准化交易对格式

        CCXT 要求格式：BTC/USDT
        如果输入是 BTCUSDT，自动转换

        Args:
            symbol: 原始交易对符号

        Returns:
            标准化后的交易对
        """
        if "/" in symbol:
            return symbol

        # 常见交易对后缀
        quote_currencies = ["USDT", "USDC", "BUSD", "USD", "BTC", "ETH"]
        for quote in quote_currencies:
            if symbol.endswith(quote):
                base = symbol[: -len(quote)]
                return f"{base}/{quote}"

        # 无法识别，返回原样
        logger.warning(f"Cannot normalize symbol: {symbol}, using as-is")
        return symbol

    def _normalize_status(self, ccxt_status: str) -> str:
        """
        标准化订单状态

        CCXT 状态：open, closed, canceled, expired, rejected
        项目状态：PENDING, FILLED, CANCELLED, REJECTED

        Args:
            ccxt_status: CCXT 原始状态

        Returns:
            标准化状态
        """
        status_mapping = {
            "open": "PENDING",
            "closed": "FILLED",
            "canceled": "CANCELLED",
            "cancelled": "CANCELLED",
            "expired": "CANCELLED",
            "rejected": "REJECTED",
        }
        return status_mapping.get(ccxt_status.lower(), ccxt_status.upper())

    def _format_position(self, position: dict[str, Any]) -> dict[str, Any]:
        """
        格式化持仓信息

        Args:
            position: CCXT 原始持仓

        Returns:
            标准化持仓信息
        """
        return {
            "symbol": position["symbol"],
            "side": position["side"],  # long or short
            "contracts": str(position.get("contracts", 0)),
            "notional": str(position.get("notional", 0)),
            "unrealized_pnl": str(position.get("unrealizedPnl", 0)),
            "percentage": str(position.get("percentage", 0)),
            "leverage": str(position.get("leverage", 1)),
            "liquidation_price": str(position.get("liquidationPrice", 0)),
        }
