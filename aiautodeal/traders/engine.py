"""
Async engine that lets configured AI traders run autonomously.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from json import JSONDecodeError
from typing import Any, Mapping
from uuid import UUID

from aiautodeal.adapters.ai import system_message, user_message
from aiautodeal.adapters.market.ccxt_feed import Bar, fetch_ohlcv_many
from aiautodeal.config import settings
from aiautodeal.db.session import get_session
from aiautodeal.events import SignalDirection, SignalIntent
from aiautodeal.execution.orchestrator import ExecutionOrchestrator
from aiautodeal.models import AITraderLog, Account
from aiautodeal.risk.engine import RiskEngine
from aiautodeal.services.container import (
    get_ai_client,
    get_execution_orchestrator,
    get_risk_engine,
)

from .profiles import AITraderProfile, get_default_trader_profiles

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class SymbolAnalytics:
    symbol: str
    price: float
    change_pct_24h: float
    ema_fast: float
    ema_slow: float
    rsi: float | None
    atr_pct: float | None
    latest_volume: float
    timestamp: datetime

    def to_prompt_dict(self) -> dict[str, float]:
        return {
            "symbol": self.symbol,
            "price": round(self.price, 6),
            "change_pct_24h": round(self.change_pct_24h, 4),
            "ema_fast": round(self.ema_fast, 6),
            "ema_slow": round(self.ema_slow, 6),
            "rsi": round(self.rsi, 4) if self.rsi is not None else None,
            "atr_pct": round(self.atr_pct, 6) if self.atr_pct is not None else None,
            "volume": round(self.latest_volume, 4),
        }

    def to_feature_dict(self) -> dict[str, float]:
        feats = {
            f"{self.symbol}_price": self.price,
            f"{self.symbol}_change_pct": self.change_pct_24h,
            f"{self.symbol}_ema_fast": self.ema_fast,
            f"{self.symbol}_ema_slow": self.ema_slow,
        }
        if self.rsi is not None:
            feats[f"{self.symbol}_rsi"] = self.rsi
        if self.atr_pct is not None:
            feats[f"{self.symbol}_atr_pct"] = self.atr_pct
        return feats


@dataclass(slots=True)
class TraderDecision:
    symbol: str
    direction: SignalDirection
    confidence: float
    position_pct: float
    reason: str
    take_profit: float | None = None
    stop_loss: float | None = None
    valid_minutes: int | None = None


class AITraderEngine:
    """
    Coordinates market polling, prompt construction, risk checks, and execution for AI traders.
    """

    def __init__(self, profiles: list[AITraderProfile] | None = None) -> None:
        self.settings = settings.ai_traders
        self.profiles = profiles or get_default_trader_profiles()
        self._risk_engine: RiskEngine = get_risk_engine()
        self._orchestrator: ExecutionOrchestrator = get_execution_orchestrator()
        self._ai_client = None
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()
        self._last_run: dict[str, datetime] = {}

    async def start(self) -> None:
        if not self.settings.enabled:
            logger.info("AI trader runtime disabled via config")
            return
        if not self.profiles:
            logger.warning("AI trader runtime enabled but no profiles configured")
            return
        if self._task and not self._task.done():
            logger.info("AI trader runtime already running")
            return
        logger.info(
            "Starting AI trader runtime with %s profiles (poll_interval=%ss)",
            len(self.profiles),
            self.settings.poll_interval_sec,
        )
        try:
            self._ai_client = get_ai_client()
        except ValueError as exc:
            logger.warning("AI trader runtime disabled: %s", exc)
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        if not self._task:
            return
        self._stop_event.set()
        await self._task
        self._task = None
        logger.info("AI trader runtime stopped")
        if self._ai_client:
            try:
                await self._ai_client.close()
            finally:
                self._ai_client = None

    async def _run_loop(self) -> None:
        poll_interval = max(self.settings.poll_interval_sec, 60)
        while not self._stop_event.is_set():
            try:
                await self._execute_cycle()
            except Exception:
                logger.exception("AI trader cycle failed")
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=poll_interval)
            except asyncio.TimeoutError:
                continue

    async def _execute_cycle(self) -> None:
        market_ctx = await self._fetch_market_context()
        if not market_ctx:
            logger.warning("Skipping trader cycle due to missing market context")
            return
        for profile in self.profiles[: self.settings.max_parallel_traders]:
            if not self._can_run_profile(profile):
                continue
            await self._run_profile(profile, market_ctx)

    def _can_run_profile(self, profile: AITraderProfile) -> bool:
        last = self._last_run.get(profile.key)
        if not last:
            return True
        return (datetime.utcnow() - last).total_seconds() >= profile.cooldown_seconds

    async def _run_profile(
        self,
        profile: AITraderProfile,
        market_ctx: dict[str, SymbolAnalytics],
    ) -> None:
        if self._ai_client is None:
            logger.error("AI client is not initialized; skipping trader run")
            return
        account_snapshot = self._fetch_account_context(profile.account_name)
        if account_snapshot is None:
            self._log(profile, None, "ERROR", "Account not found", {"account_name": profile.account_name})
            return

        symbol_context = {
            sym: market_ctx[sym].to_prompt_dict()
            for sym in profile.symbols
            if sym in market_ctx
        }
        if not symbol_context:
            self._log(
                profile,
                None,
                "MARKET",
                "No symbols available with recent bars",
                {"symbols": profile.symbols},
                account_snapshot["id"],
            )
            return

        prompt = profile.build_prompt(symbol_context, account_snapshot["summary"])
        self._log(profile, None, "PROMPT", "Dispatching LLM prompt", {"prompt": prompt[:2000]}, account_snapshot["id"])
        try:
            response = await self._ai_client.chat(
                [
                    system_message("You are an autonomous crypto trader. Reply with minified JSON only."),
                    user_message(prompt),
                ],
                model=profile.llm_model,
                temperature=profile.temperature,
                max_tokens=600,
                **profile.extra_params,
            )
        except Exception as exc:
            self._log(profile, None, "ERROR", "LLM call failed", {"error": str(exc)}, account_snapshot["id"])
            return

        decision = self._parse_decision(response.content, profile, symbol_context)
        if decision is None:
            self._log(profile, None, "ERROR", "Failed to parse decision", {"raw": response.content[:500]}, account_snapshot["id"])
            return

        if decision.direction == SignalDirection.FLAT:
            self._log(
                profile,
                decision.symbol,
                "SKIP",
                "Decision is FLAT/neutral",
                {"reason": decision.reason},
                account_snapshot["id"],
            )
            self._last_run[profile.key] = datetime.utcnow()
            return

        self._log(
            profile,
            decision.symbol,
            "DECISION",
            "LLM decision received",
            {
                "direction": decision.direction.value,
                "confidence": decision.confidence,
                "reason": decision.reason,
                "position_pct": decision.position_pct,
            },
            account_snapshot["id"],
        )

        if decision.confidence < self.settings.min_confidence:
            self._log(
                profile,
                decision.symbol,
                "SKIP",
                "Confidence below threshold",
                {"confidence": decision.confidence, "threshold": self.settings.min_confidence},
                account_snapshot["id"],
            )
            self._last_run[profile.key] = datetime.utcnow()
            return

        analytics = market_ctx.get(decision.symbol)
        if analytics is None:
            self._log(profile, decision.symbol, "SKIP", "Missing analytics for decided symbol", {}, account_snapshot["id"])
            self._last_run[profile.key] = datetime.utcnow()
            return

        qty = self._calculate_quantity(profile, account_snapshot["equity"], analytics, decision)
        if qty <= 0:
            self._log(profile, decision.symbol, "SKIP", "Calculated size is zero", {}, account_snapshot["id"])
            self._last_run[profile.key] = datetime.utcnow()
            return

        ttl_ms = (
            int(timedelta(minutes=decision.valid_minutes).total_seconds() * 1000)
            if decision.valid_minutes
            else settings.execution.default_ttl_ms
        )
        features = analytics.to_feature_dict()
        intent = SignalIntent(
            model_id=profile.model_id,
            account_id=account_snapshot["id"],
            symbol=decision.symbol,
            direction=decision.direction,
            target_quantity=qty,
            max_slippage_bps=settings.execution.default_max_slippage_bps,
            ttl_ms=ttl_ms,
            features=features,
            metadata={
                "reason": decision.reason,
                "confidence": decision.confidence,
                "take_profit": decision.take_profit,
                "stop_loss": decision.stop_loss,
                "profile": profile.key,
                "llm_model": profile.llm_model,
            },
        )

        risk_result = self._risk_engine.evaluate(intent)
        self._log(
            profile,
            decision.symbol,
            "RISK",
            "Risk evaluation completed",
            {"approved": risk_result.approved, "reason": risk_result.reason},
            account_snapshot["id"],
        )
        if not risk_result.approved:
            self._last_run[profile.key] = datetime.utcnow()
            return

        try:
            exec_result = await self._orchestrator.process_intent(intent)
        except Exception as exc:
            self._log(profile, decision.symbol, "ERROR", "Execution failed", {"error": str(exc)}, account_snapshot["id"])
            self._last_run[profile.key] = datetime.utcnow()
            return

        if exec_result is None:
            self._log(profile, decision.symbol, "SKIP", "Execution skipped (stale intent?)", {}, account_snapshot["id"])
        else:
            self._log(
                profile,
                decision.symbol,
                "ORDER",
                "Order submitted",
                {
                    "order_id": str(exec_result.order_id),
                    "broker_order_id": exec_result.broker_order_id,
                    "status": exec_result.status,
                },
                account_snapshot["id"],
            )

        self._last_run[profile.key] = datetime.utcnow()

    async def _fetch_market_context(self) -> dict[str, SymbolAnalytics]:
        exchange_id = self.settings.exchange_id
        if not exchange_id:
            logger.error("AI trader exchange_id is not configured")
            return {}
        symbols = sorted({sym for profile in self.profiles for sym in profile.symbols})
        if not symbols:
            return {}
        try:
            raw = await fetch_ohlcv_many(
                exchange_id=exchange_id,
                symbols=symbols,
                timeframe=self.settings.timeframe,
                limit=max(self.settings.lookback_bars, 60),
            )
        except Exception as exc:
            logger.error("Failed to load OHLCV for AI traders: %s", exc)
            return {}

        analytics: dict[str, SymbolAnalytics] = {}
        for symbol, bars in raw.items():
            summary = self._build_symbol_analytics(symbol, bars)
            if summary:
                analytics[symbol] = summary
        return analytics

    def _build_symbol_analytics(self, symbol: str, bars: list[Bar]) -> SymbolAnalytics | None:
        if len(bars) < 20:
            return None
        closes = [bar.close for bar in bars]
        highs = [bar.high for bar in bars]
        lows = [bar.low for bar in bars]
        volumes = [bar.volume for bar in bars]
        price = closes[-1]
        change_pct = ((closes[-1] - closes[0]) / closes[0]) * 100 if closes[0] else 0.0
        ema_fast = self._ema(closes, 12)
        ema_slow = self._ema(closes, 26)
        rsi = self._rsi(closes, 14)
        atr = self._atr(highs, lows, closes, 14)
        atr_pct = (atr / price) * 100 if atr and price else None
        ts = datetime.fromtimestamp(bars[-1].timestamp / 1000, tz=timezone.utc)
        return SymbolAnalytics(
            symbol=symbol,
            price=price,
            change_pct_24h=change_pct,
            ema_fast=ema_fast,
            ema_slow=ema_slow,
            rsi=rsi,
            atr_pct=atr_pct,
            latest_volume=volumes[-1],
            timestamp=ts,
        )

    def _fetch_account_context(self, account_name: str) -> dict[str, Any] | None:
        with get_session() as session:
            account = session.query(Account).filter(Account.name == account_name).one_or_none()
            if not account:
                return None
            return {
                "id": account.id,
                "summary": {
                    "equity": account.equity,
                    "buying_power": account.buying_power,
                    "is_live": account.is_live,
                },
                "equity": account.equity,
            }

    def _calculate_quantity(
        self,
        profile: AITraderProfile,
        equity: float,
        analytics: SymbolAnalytics,
        decision: TraderDecision,
    ) -> float:
        pct = max(decision.position_pct or profile.min_position_pct, profile.min_position_pct)
        pct = min(pct, profile.max_position_pct)
        notional = equity * pct
        if notional <= 0 or analytics.price <= 0:
            return 0.0
        qty = notional / analytics.price
        return max(qty, profile.min_quantity)

    def _parse_decision(
        self,
        text: str,
        profile: AITraderProfile,
        context: Mapping[str, dict[str, float]],
    ) -> TraderDecision | None:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            parts = cleaned.split("```")
            cleaned = parts[1] if len(parts) > 1 else cleaned
        cleaned = cleaned.strip()
        try:
            data = json.loads(cleaned)
        except JSONDecodeError:
            return None

        symbol = data.get("symbol") or next(iter(context.keys()), None)
        if symbol is None or symbol not in context:
            return None
        direction_raw = str(data.get("direction", "")).upper()
        if direction_raw not in SignalDirection.__members__:
            return None
        direction = SignalDirection[direction_raw]
        confidence = float(data.get("confidence", 0))
        position_pct = float(data.get("position_pct", profile.max_position_pct))
        reason = str(data.get("reason", "")).strip() or "no_reason"

        take_profit = data.get("take_profit")
        stop_loss = data.get("stop_loss")
        valid_minutes = data.get("valid_minutes")

        return TraderDecision(
            symbol=symbol,
            direction=direction,
            confidence=confidence,
            position_pct=position_pct,
            reason=reason,
            take_profit=float(take_profit) if take_profit else None,
            stop_loss=float(stop_loss) if stop_loss else None,
            valid_minutes=int(valid_minutes) if valid_minutes else None,
        )

    def _ema(self, values: list[float], period: int) -> float:
        if not values:
            return 0.0
        k = 2 / (period + 1)
        ema_val = values[0]
        for val in values[1:]:
            ema_val = val * k + ema_val * (1 - k)
        return ema_val

    def _rsi(self, closes: list[float], period: int) -> float | None:
        if len(closes) <= period:
            return None
        gains = []
        losses = []
        for i in range(1, len(closes)):
            delta = closes[i] - closes[i - 1]
            if delta >= 0:
                gains.append(delta)
                losses.append(0.0)
            else:
                gains.append(0.0)
                losses.append(abs(delta))
        avg_gain = sum(gains[-period:]) / period
        avg_loss = sum(losses[-period:]) / period
        if avg_loss == 0:
            return 100.0
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    def _atr(self, highs: list[float], lows: list[float], closes: list[float], period: int) -> float | None:
        if len(highs) <= period:
            return None
        trs: list[float] = []
        for i in range(1, len(highs)):
            high = highs[i]
            low = lows[i]
            prev_close = closes[i - 1]
            tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
            trs.append(tr)
        if len(trs) < period:
            return None
        return sum(trs[-period:]) / period

    def _log(
        self,
        profile: AITraderProfile,
        symbol: str | None,
        action: str,
        message: str,
        payload: dict[str, Any],
        account_id: UUID | None = None,
    ) -> None:
        normalized_payload = self._normalize_payload(payload)
        with get_session() as session:
            log_entry = AITraderLog(
                trader_id=profile.key,
                model_id=profile.model_id,
                account_id=account_id,
                symbol=symbol or "N/A",
                action=action,
                message=message,
                payload=normalized_payload,
            )
            session.add(log_entry)

    @staticmethod
    def _normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
        def _default(obj: Any) -> Any:
            if isinstance(obj, datetime):
                return obj.isoformat()
            return str(obj)

        try:
            return json.loads(json.dumps(payload, default=_default))
        except Exception:
            return {"raw": str(payload)}
