"""
Risk engine validating signal intents before execution.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

from aiautodeal.config import settings
from aiautodeal.events import RiskDecisionEvent, SignalDirection, SignalIntent
from aiautodeal.models import Account, Position, RiskDecision, Signal
from aiautodeal.db.session import get_session

logger = logging.getLogger(__name__)


@dataclass
class RiskDecisionResult:
    approved: bool
    reason: str


class RiskEngine:
    def evaluate(self, intent: SignalIntent) -> RiskDecisionResult:
        account = self._get_account(intent.account_id)
        if not account:
            return self._persist_decision(intent, False, "Account not found")

        exposure_pct = self._calculate_exposure_pct(account, intent)
        if exposure_pct > settings.risk.max_single_position_pct:
            return self._persist_decision(intent, False, "Position concentration limit breached")

        leverage = self._calculate_leverage(account)
        if leverage > settings.risk.max_leverage:
            return self._persist_decision(intent, False, "Leverage limit breached")

        return self._persist_decision(intent, True, "Approved")

    def _get_account(self, account_id):
        with get_session() as session:
            return session.get(Account, account_id)

    def _calculate_exposure_pct(self, account: Account, intent: SignalIntent) -> float:
        """
        Rough exposure percentage by comparing desired value to equity.
        """
        with get_session() as session:
            position = (
                session.query(Position)
                .filter(Position.account_id == account.id, Position.symbol == intent.symbol)
                .one_or_none()
            )
        current_qty = position.quantity if position else 0.0
        direction_multiplier = 1 if intent.direction == SignalDirection.LONG else -1
        target_qty = current_qty + (intent.target_quantity * direction_multiplier)
        # Simplified assumption of unit price = 1 for skeleton; real implementation uses latest price.
        price = self._resolve_price_hint(intent)
        target_value = abs(target_qty) * price
        equity_base = account.equity or account.buying_power or 1.0
        return target_value / max(equity_base, 1.0)

    def _calculate_leverage(self, account: Account) -> float:
        buying_power = max(account.buying_power, 1.0)
        return buying_power / max(account.equity, 1.0)

    def _persist_decision(self, intent: SignalIntent, approved: bool, reason: str) -> RiskDecisionResult:
        with get_session() as session:
            # First, ensure Signal record exists (required for foreign key constraint)
            signal = session.get(Signal, intent.id)
            if not signal:
                signal = Signal(
                    id=intent.id,
                    model_id=intent.model_id,
                    symbol=intent.symbol,
                    direction=intent.direction.value,
                    score=0.0,  # Intent doesn't have score, use default
                    confidence=0.0,  # Intent doesn't have confidence, use default
                    features_json=intent.features,
                )
                session.add(signal)
                session.flush()

            # Now create risk decision with valid foreign key
            decision = RiskDecision(
                signal_id=intent.id,
                action="APPROVED" if approved else "REJECTED",
                reason=reason,
                limits_snapshot={
                    "max_leverage": settings.risk.max_leverage,
                    "max_single_position_pct": settings.risk.max_single_position_pct,
                },
            )
            session.add(decision)
            session.flush()
        logger.info("Risk decision intent_id=%s approved=%s reason=%s", intent.id, approved, reason)
        return RiskDecisionResult(approved=approved, reason=reason)

    @staticmethod
    def _resolve_price_hint(intent: SignalIntent) -> float:
        """
        Try to infer a reasonable price for exposure checks from intent features / metadata.
        """
        symbol_key = f"{intent.symbol}_price"
        features_price = intent.features.get(symbol_key)
        if isinstance(features_price, (int, float)) and features_price > 0:
            return float(features_price)
        meta_price = intent.metadata.get("price") or intent.metadata.get("last_price")
        if isinstance(meta_price, (int, float)) and meta_price > 0:
            return float(meta_price)
        return 1.0

    def to_event(self, intent: SignalIntent, result: RiskDecisionResult) -> RiskDecisionEvent:
        return RiskDecisionEvent(
            intent_id=intent.id,
            approved=result.approved,
            reason=result.reason,
            risk_limits={
                "max_leverage": settings.risk.max_leverage,
                "max_single_position_pct": settings.risk.max_single_position_pct,
            },
            created_at=datetime.utcnow(),
        )
