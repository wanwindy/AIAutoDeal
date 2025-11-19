"""
RAG增强交易决策系统 - 知识库模块
用于构建和管理交易相关的向量知识库
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import json
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, desc, text

from ...database.base import get_async_session
from ...database.models import MarketData, Signal, AITraderLog
from .vector_store import VectorStore
from .embeddings import EmbeddingService
from .data_sources import DataSourceManager

logger = logging.getLogger(__name__)

class KnowledgeType(Enum):
    """知识类型枚举"""
    TECHNICAL_PATTERN = "technical_pattern"      # 技术分析模式
    FUNDAMENTAL_EVENT = "fundamental_event"      # 基本面事件
    NEWS_SENTIMENT = "news_sentiment"           # 新闻情绪
    MARKET_REGIME = "market_regime"             # 市场制度
    TRADING_RULE = "trading_rule"               # 交易规则
    HISTORICAL_ANALOG = "historical_analog"     # 历史相似案例
    RISK_EVENT = "risk_event"                   # 风险事件

@dataclass
class KnowledgeItem:
    """知识项数据结构"""
    id: str
    type: KnowledgeType
    title: str
    content: str
    metadata: Dict[str, Any]
    embedding: Optional[np.ndarray] = None
    created_at: datetime = None
    updated_at: datetime = None
    relevance_score: float = 0.0
    confidence: float = 0.0

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.updated_at is None:
            self.updated_at = datetime.utcnow()

class KnowledgeBase:
    """RAG增强交易知识库"""

    def __init__(self):
        self.vector_store = VectorStore()
        self.embedding_service = EmbeddingService()
        self.data_source_manager = DataSourceManager()
        self._knowledge_cache = {}

    async def initialize(self):
        """初始化知识库"""
        logger.info("初始化RAG知识库...")
        await self.vector_store.initialize()
        await self.embedding_service.initialize()
        await self.data_source_manager.initialize()

        # 加载现有知识
        await self._load_existing_knowledge()

        # 构建初始知识库
        await self._build_initial_knowledge()

        logger.info("RAG知识库初始化完成")

    async def add_knowledge(self, item: KnowledgeItem) -> bool:
        """添加知识项到知识库"""
        try:
            # 生成向量嵌入
            if item.embedding is None:
                item.embedding = await self.embedding_service.encode(
                    f"{item.title}\n{item.content}"
                )

            # 存储到向量数据库
            vector_id = await self.vector_store.add_vector(
                vector=item.embedding,
                metadata={
                    "id": item.id,
                    "type": item.type.value,
                    "title": item.title,
                    "content": item.content,
                    "metadata": item.metadata,
                    "created_at": item.created_at.isoformat(),
                    "updated_at": item.updated_at.isoformat()
                }
            )

            # 缓存知识项
            self._knowledge_cache[item.id] = item

            logger.info(f"成功添加知识项: {item.id} ({item.type.value})")
            return True

        except Exception as e:
            logger.error(f"添加知识项失败: {e}")
            return False

    async def search_knowledge(
        self,
        query: str,
        knowledge_types: Optional[List[KnowledgeType]] = None,
        limit: int = 10,
        similarity_threshold: float = 0.7
    ) -> List[KnowledgeItem]:
        """搜索相关知识"""
        try:
            # 生成查询向量
            query_embedding = await self.embedding_service.encode(query)

            # 构建搜索过滤条件
            metadata_filter = None
            if knowledge_types:
                metadata_filter = {
                    "type": {"$in": [t.value for t in knowledge_types]}
                }

            # 执行向量搜索
            search_results = await self.vector_store.search(
                vector=query_embedding,
                limit=limit,
                metadata_filter=metadata_filter,
                similarity_threshold=similarity_threshold
            )

            # 转换为KnowledgeItem对象
            results = []
            for result in search_results:
                metadata = result["metadata"]
                item = KnowledgeItem(
                    id=metadata["id"],
                    type=KnowledgeType(metadata["type"]),
                    title=metadata["title"],
                    content=metadata["content"],
                    metadata=metadata["metadata"],
                    relevance_score=result["score"],
                    created_at=datetime.fromisoformat(metadata["created_at"]),
                    updated_at=datetime.fromisoformat(metadata["updated_at"])
                )
                results.append(item)

            return results

        except Exception as e:
            logger.error(f"搜索知识失败: {e}")
            return []

    async def get_context_for_symbol(
        self,
        symbol: str,
        market_data: Dict[str, Any],
        knowledge_types: Optional[List[KnowledgeType]] = None
    ) -> Dict[str, Any]:
        """获取特定标的的增强上下文"""
        try:
            # 构建查询
            query = f"""
            分析标的 {symbol} 的当前市场情况：
            价格: {market_data.get('price', 'N/A')}
            成交量: {market_data.get('volume', 'N/A')}
            技术指标: {market_data.get('indicators', {})}
            """

            # 搜索相关知识
            knowledge_items = await self.search_knowledge(
                query=query,
                knowledge_types=knowledge_types,
                limit=15
            )

            # 按类型组织知识
            context = {
                "symbol": symbol,
                "query": query.strip(),
                "knowledge": {
                    "technical_patterns": [],
                    "fundamental_events": [],
                    "news_sentiment": [],
                    "market_regime": [],
                    "trading_rules": [],
                    "historical_analogs": [],
                    "risk_events": []
                },
                "total_items": len(knowledge_items),
                "generated_at": datetime.utcnow().isoformat()
            }

            # 分类知识项
            for item in knowledge_items:
                context_key = item.type.value
                if context_key in context["knowledge"]:
                    context["knowledge"][context_key].append({
                        "id": item.id,
                        "title": item.title,
                        "content": item.content,
                        "relevance_score": item.relevance_score,
                        "metadata": item.metadata
                    })

            return context

        except Exception as e:
            logger.error(f"获取标的上文失败: {e}")
            return {}

    async def _load_existing_knowledge(self):
        """加载现有知识库数据"""
        try:
            # 这里可以从数据库加载历史知识
            # 暂时跳过，后续实现
            pass
        except Exception as e:
            logger.error(f"加载现有知识失败: {e}")

    async def _build_initial_knowledge(self):
        """构建初始知识库"""
        try:
            logger.info("构建初始知识库...")

            # 添加技术分析模式知识
            await self._add_technical_patterns()

            # 添加交易规则知识
            await self._add_trading_rules()

            # 添加风险事件知识
            await self._add_risk_events()

            # 添加市场制度知识
            await self._add_market_regime_knowledge()

            logger.info("初始知识库构建完成")

        except Exception as e:
            logger.error(f"构建初始知识库失败: {e}")

    async def _add_technical_patterns(self):
        """添加技术分析模式知识"""
        patterns = [
            {
                "title": "MACD金叉买入信号",
                "content": "当MACD线从下向上穿越信号线时，通常被视为买入信号。该形态表明短期移动平均线正在超越长期移动平均线，可能预示价格上涨趋势的开始。",
                "metadata": {
                    "indicators": ["MACD", "EMA"],
                    "signal_type": "bullish",
                    "timeframe": ["4h", "1d"],
                    "confidence": 0.75
                }
            },
            {
                "title": "RSI超卖反弹机会",
                "content": "当RSI指标低于30时，表明资产处于超卖状态，可能出现反弹。但需要结合成交量和趋势进行确认，避免在下跌趋势中盲目抄底。",
                "metadata": {
                    "indicators": ["RSI"],
                    "signal_type": "bullish_reversal",
                    "conditions": ["RSI < 30", "volume_increase"],
                    "confidence": 0.65
                }
            },
            {
                "title": "布林带突破策略",
                "content": "价格突破布林带上轨时，表明强势上涨，可能继续上行；跌破下轨时，可能继续下跌。但需要注意假突破风险，建议结合成交量确认。",
                "metadata": {
                    "indicators": ["Bollinger Bands", "Volume"],
                    "signal_type": "trend_following",
                    "risk_level": "medium",
                    "confidence": 0.70
                }
            },
            {
                "title": "支撑位反弹买入",
                "content": "当价格接近关键支撑位并出现反弹信号时，可以考虑买入。支撑位通常是历史价格低点、均线位置或斐波那契回调位。",
                "metadata": {
                    "indicators": ["Support/Resistance", "Price Action"],
                    "signal_type": "support_bounce",
                    "confirmation": ["hammer_candle", "volume_spike"],
                    "confidence": 0.72
                }
            },
            {
                "title": "头肩顶形态卖出",
                "content": "头肩顶是经典的看跌反转形态，当价格跌破颈线位时确认形态，通常会有一波下跌行情。适合在右肩形成或颈线突破时做空。",
                "metadata": {
                    "pattern": "head_and_shoulders_top",
                    "signal_type": "bearish_reversal",
                    "confirmation": ["neckline_break", "volume_increase"],
                    "confidence": 0.80
                }
            }
        ]

        for i, pattern in enumerate(patterns):
            item = KnowledgeItem(
                id=f"tech_pattern_{i+1:03d}",
                type=KnowledgeType.TECHNICAL_PATTERN,
                title=pattern["title"],
                content=pattern["content"],
                metadata=pattern["metadata"],
                confidence=pattern["metadata"]["confidence"]
            )
            await self.add_knowledge(item)

    async def _add_trading_rules(self):
        """添加交易规则知识"""
        rules = [
            {
                "title": "风险控制基本原则",
                "content": "单笔交易损失不应超过账户总资金的2%。设置止损位是强制要求，止损幅度应根据标的波动率和交易时间框架调整。",
                "metadata": {
                    "category": "risk_management",
                    "max_loss_percent": 2.0,
                    "mandatory_stop_loss": True,
                    "priority": "high"
                }
            },
            {
                "title": "仓位管理策略",
                "content": "根据账户规模和风险承受能力分配仓位。高置信度信号可使用3-5%仓位，中等置信度使用1-3%，低置信度不超过1%。",
                "metadata": {
                    "category": "position_sizing",
                    "high_confidence": 0.05,
                    "medium_confidence": 0.03,
                    "low_confidence": 0.01,
                    "priority": "high"
                }
            },
            {
                "title": "交易时间窗口选择",
                "content": "选择流动性充足的时间段进行交易，避开重要经济数据发布时段。美股最佳交易时间为美东时间9:30-16:00，加密货币24小时但需注意亚洲和欧美时段的流动性差异。",
                "metadata": {
                    "category": "timing",
                    "recommended_hours": ["09:30-16:00_EST"],
                    "avoid_events": ["FOMC", "CPI", "NFP"],
                    "priority": "medium"
                }
            },
            {
                "title": "止盈策略设定",
                "content": "采用动态止盈策略，根据技术位调整。风险回报比至少保持1:2，强势趋势可采用移动止损，震荡行情采用固定止盈目标。",
                "metadata": {
                    "category": "profit_taking",
                    "min_rr_ratio": 2.0,
                    "methods": ["fixed_target", "trailing_stop"],
                    "priority": "medium"
                }
            },
            {
                "title": "市场环境适应性",
                "content": "根据市场环境调整交易策略：趋势市场采用突破策略，震荡市场采用均值回归策略，避免在不确定环境中过度交易。",
                "metadata": {
                    "category": "market_adaptation",
                    "trending_market": "breakout_strategy",
                    "ranging_market": "mean_reversion",
                    "uncertain_market": "reduce_trading",
                    "priority": "high"
                }
            }
        ]

        for i, rule in enumerate(rules):
            item = KnowledgeItem(
                id=f"trading_rule_{i+1:03d}",
                type=KnowledgeType.TRADING_RULE,
                title=rule["title"],
                content=rule["content"],
                metadata=rule["metadata"]
            )
            await self.add_knowledge(item)

    async def _add_risk_events(self):
        """添加风险事件知识"""
        events = [
            {
                "title": "美联储利率决议影响",
                "content": "FOMC会议通常导致市场大幅波动，特别是对利率敏感的资产。建议在决议前减仓，会后根据市场反应再做决策。历史数据显示，加息周期中成长股通常承压，价值股相对抗跌。",
                "metadata": {
                    "event_type": "central_bank",
                    "impact_level": "high",
                    "affected_assets": ["stocks", "bonds", "forex"],
                    "preparation": ["reduce_position", "set_wider_stops"]
                }
            },
            {
                "title": "通胀数据发布风险",
                "content": "CPI和PCE数据直接影响货币政策预期，数据超预期可能导致市场剧烈波动。建议在数据发布前对冲或清仓，避免单边风险敞口。",
                "metadata": {
                    "event_type": "economic_data",
                    "impact_level": "high",
                    "affected_assets": ["all_markets"],
                    "preparation": ["hedge_positions", "avoid_new_trades"]
                }
            },
            {
                "title": "黑天鹅事件应对",
                "content": "不可预测的重大事件（如疫情、战争、金融危机）会导致市场恐慌性抛售。应对策略：1）立即降低杠杆；2）增加现金比例；3）关注避险资产；4）避免盲目抄底。",
                "metadata": {
                    "event_type": "black_swan",
                    "impact_level": "extreme",
                    "response": ["deleverage", "increase_cash", "safe_haven_assets"],
                    "psychological": ["avoid_fear", "stick_to_plan"]
                }
            },
            {
                "title": "技术性突破假信号",
                "content": "假突破是常见的技术陷阱，特别是在成交量不足的情况下。识别方法：1）成交量确认；2）收盘价确认；3）多次测试；4）结合基本面。应对：设置较宽的止损或等待回踩确认。",
                "metadata": {
                    "event_type": "technical_trap",
                    "impact_level": "medium",
                    "identification": ["volume", "closing_price", "retest"],
                    "response": ["wider_stops", "wait_confirmation"]
                }
            },
            {
                "title": "流动性枯竭风险",
                "content": "在市场恐慌或特定时段，流动性可能急剧下降，导致滑点扩大和无法成交。识别信号：价差扩大、深度减少、成交量萎缩。应对：减少交易频率、使用限价单、避免开盘收盘时段。",
                "metadata": {
                    "event_type": "liquidity_crisis",
                    "impact_level": "high",
                    "signs": ["widening_spreads", "reducing_depth"],
                    "response": ["limit_orders", "avoid_busy_times"]
                }
            }
        ]

        for i, event in enumerate(events):
            item = KnowledgeItem(
                id=f"risk_event_{i+1:03d}",
                type=KnowledgeType.RISK_EVENT,
                title=event["title"],
                content=event["content"],
                metadata=event["metadata"]
            )
            await self.add_knowledge(item)

    async def _add_market_regime_knowledge(self):
        """添加市场制度知识"""
        regimes = [
            {
                "title": "牛市趋势特征",
                "content": "牛市特征：价格不断创新高，回调幅度有限（通常不超过20%），成交量放大，技术指标保持强势。策略：逢低买入，持有趋势股，避免频繁交易。",
                "metadata": {
                    "regime": "bull_market",
                    "characteristics": ["higher_highs", "shallow_corrections", "increasing_volume"],
                    "strategy": ["buy_dips", "trend_following"],
                    "duration": "months_to_years"
                }
            },
            {
                "title": "熊市下跌阶段",
                "content": "熊市特征：价格不断创出新低，反弹乏力，投资者情绪悲观，基本面恶化。策略：降低仓位，关注防御性资产，寻找超卖反弹机会，控制风险。",
                "metadata": {
                    "regime": "bear_market",
                    "characteristics": ["lower_lows", "weak_rallies", "negative_sentiment"],
                    "strategy": ["reduce_positions", "defensive_assets", "short_selling"],
                    "duration": "months_to_years"
                }
            },
            {
                "title": "震荡市场特征",
                "content": "震荡市特征：价格在一定区间内波动，趋势不明显，成交量相对稳定。策略：区间交易，均值回归，设置明确的支撑阻力位，避免追涨杀跌。",
                "metadata": {
                    "regime": "ranging_market",
                    "characteristics": ["sideways_movement", "clear_support_resistance"],
                    "strategy": ["range_trading", "mean_reversion"],
                    "duration": "weeks_to_months"
                }
            },
            {
                "title": "高波动率环境",
                "content": "高波动环境：价格剧烈波动，VIX指数升高，市场情绪极度敏感。策略：降低仓位规模，扩大止损幅度，避免过度杠杆，关注期权波动率交易。",
                "metadata": {
                    "regime": "high_volatility",
                    "indicators": ["high_VIX", "wide_price_ranges"],
                    "strategy": ["reduce_size", "wider_stops", "options_trading"],
                    "risk_management": ["position_sizing", "stop_adjustment"]
                }
            },
            {
                "title": "低波动率环境",
                "content": "低波动环境：价格变动缓慢，VIX指数偏低，市场相对平静。策略：可以适当增加仓位，但要注意波动率突然上升的风险，避免过度自信。",
                "metadata": {
                    "regime": "low_volatility",
                    "indicators": ["low_VIX", "narrow_price_ranges"],
                    "strategy": ["normal_positioning", "volatility_watch"],
                    "risks": ["volatility_spikes", "complacency"]
                }
            }
        ]

        for i, regime in enumerate(regimes):
            item = KnowledgeItem(
                id=f"market_regime_{i+1:03d}",
                type=KnowledgeType.MARKET_REGIME,
                title=regime["title"],
                content=regime["content"],
                metadata=regime["metadata"]
            )
            await self.add_knowledge(item)

    async def update_knowledge(self, item_id: str, updates: Dict[str, Any]) -> bool:
        """更新知识项"""
        try:
            if item_id not in self._knowledge_cache:
                return False

            item = self._knowledge_cache[item_id]

            # 更新字段
            for key, value in updates.items():
                if hasattr(item, key):
                    setattr(item, key, value)

            item.updated_at = datetime.utcnow()

            # 重新生成嵌入
            if "content" in updates or "title" in updates:
                item.embedding = await self.embedding_service.encode(
                    f"{item.title}\n{item.content}"
                )

            # 更新向量数据库
            await self.vector_store.update_vector(
                vector_id=item_id,
                vector=item.embedding,
                metadata={
                    "id": item.id,
                    "type": item.type.value,
                    "title": item.title,
                    "content": item.content,
                    "metadata": item.metadata,
                    "created_at": item.created_at.isoformat(),
                    "updated_at": item.updated_at.isoformat()
                }
            )

            logger.info(f"成功更新知识项: {item_id}")
            return True

        except Exception as e:
            logger.error(f"更新知识项失败: {e}")
            return False

    async def delete_knowledge(self, item_id: str) -> bool:
        """删除知识项"""
        try:
            # 从向量数据库删除
            await self.vector_store.delete_vector(item_id)

            # 从缓存删除
            if item_id in self._knowledge_cache:
                del self._knowledge_cache[item_id]

            logger.info(f"成功删除知识项: {item_id}")
            return True

        except Exception as e:
            logger.error(f"删除知识项失败: {e}")
            return False

    async def get_knowledge_statistics(self) -> Dict[str, Any]:
        """获取知识库统计信息"""
        try:
            stats = {
                "total_items": len(self._knowledge_cache),
                "by_type": {},
                "recent_updates": 0,
                "average_confidence": 0.0,
                "last_updated": None
            }

            # 按类型统计
            type_counts = {}
            total_confidence = 0
            recent_threshold = datetime.utcnow() - timedelta(days=7)

            for item in self._knowledge_cache.values():
                # 类型统计
                item_type = item.type.value
                type_counts[item_type] = type_counts.get(item_type, 0) + 1

                # 置信度统计
                if item.confidence:
                    total_confidence += item.confidence

                # 最近更新统计
                if item.updated_at > recent_threshold:
                    stats["recent_updates"] += 1

                # 最后更新时间
                if (stats["last_updated"] is None or
                    item.updated_at > stats["last_updated"]):
                    stats["last_updated"] = item.updated_at

            stats["by_type"] = type_counts
            if len(self._knowledge_cache) > 0:
                stats["average_confidence"] = total_confidence / len(self._knowledge_cache)

            if stats["last_updated"]:
                stats["last_updated"] = stats["last_updated"].isoformat()

            return stats

        except Exception as e:
            logger.error(f"获取知识库统计失败: {e}")
            return {}

    async def close(self):
        """关闭知识库"""
        try:
            await self.vector_store.close()
            logger.info("RAG知识库已关闭")
        except Exception as e:
            logger.error(f"关闭知识库失败: {e}")