"""
Execution orchestrator turning signal intents into broker orders.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_fixed

from aiautodeal.adapters import BrokerClient, OrderSubmission
from aiautodeal.config import settings
from aiautodeal.events import EventBus, OrderEvent, SignalDirection, SignalIntent
from aiautodeal.models import Order, Trade
from aiautodeal.db.session import get_session

logger = logging.getLogger(__name__)


@dataclass
class IntentExecutionResult:
    order_id: uuid.UUID
    broker_order_id: str
    status: str


class ExecutionOrchestrator:
    def __init__(self, broker_client: BrokerClient, event_bus: EventBus) -> None:
        self.broker_client = broker_client
        self.event_bus = event_bus

    async def process_intent(self, intent: SignalIntent) -> IntentExecutionResult | None:
        if not self._is_intent_fresh(intent):
            logger.warning("Intent expired intent_id=%s", intent.id)
            return None

        if intent.direction == SignalDirection.FLAT or intent.target_quantity == 0:
            logger.info("Intent skipped (flat or zero quantity) intent_id=%s", intent.id)
            return None

        side = "buy" if intent.direction == SignalDirection.LONG else "sell"
        # Handle negative quantities (for SHORT direction or position reduction)
        actual_qty = abs(intent.target_quantity)

        order_submission = OrderSubmission(
            symbol=intent.symbol,
            side=side,
            quantity=actual_qty,
            order_type="market",
            intent_id=intent.id,
        )

        logger.info("Executing intent intent_id=%s payload=%s", intent.id, order_submission.model_dump())

        async for attempt in AsyncRetrying(
            wait=wait_fixed(1),
            stop=stop_after_attempt(3),
            retry=retry_if_exception_type(Exception),
            reraise=True,
        ):
            with attempt:
                state = await self.broker_client.submit_order(intent.account_id, order_submission)
                order_record = self._persist_order(intent, state)
                self._publish_order_event(order_record)
                return IntentExecutionResult(
                    order_id=order_record.id,
                    broker_order_id=state.broker_order_id,
                    status=state.status,
                )
        return None

    def _persist_order(self, intent: SignalIntent, state) -> Order:
        with get_session() as session:
            order = Order(
                account_id=intent.account_id,
                signal_id=intent.id,  # Link to signal created by risk engine
                model_id=intent.model_id,
                symbol=intent.symbol,
                side="BUY" if intent.direction == SignalDirection.LONG else "SELL",
                order_type="MARKET",
                quantity=abs(intent.target_quantity),
                status=state.status,
                broker_order_id=state.broker_order_id,
                intent_id=intent.id,
            )
            session.add(order)
            session.flush()
            # 按照回报即时生成成交记录（用于排行榜等后续计算）
            try:
                filled = float(getattr(state, "filled_qty", 0.0) or 0.0)
                price = getattr(state, "avg_fill_price", None)
                if state.status in {"FILLED", "PARTIAL", "PARTIALLY_FILLED"} and filled > 0 and price:
                    trade = Trade(
                        order_id=order.id,
                        fill_price=float(price),
                        fill_qty=filled,
                        fee=0.0,
                    )
                    session.add(trade)
                    session.flush()
            except Exception:
                # 不阻断主流程：成交写入失败仅记录日志（可扩展为重试任务）
                logger.exception("Failed to persist trade for order %s", order.id)
            return order

    def _publish_order_event(self, order: Order) -> None:
        event = OrderEvent(
            order_id=order.id,
            account_id=order.account_id,
            model_id=order.model_id,
            symbol=order.symbol,
            side=order.side,
            order_type=order.order_type,
            quantity=order.quantity,
            status=order.status,
            broker_order_id=order.broker_order_id,
            intent_id=order.intent_id,
        )
        self.event_bus.publish(settings.kafka.order_topic, event.model_dump())

    def _is_intent_fresh(self, intent: SignalIntent) -> bool:
        ttl = timedelta(milliseconds=intent.ttl_ms or settings.execution.default_ttl_ms)
        return intent.created_at + ttl > datetime.utcnow()
