"""
Trader profile definitions and persona-specific prompt builders.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence


def _load_prompt_template() -> str:
    doc_path = Path(__file__).resolve().parents[2] / "docs" / "log.md"
    try:
        return doc_path.read_text(encoding="utf-8").strip()
    except Exception:
        return (
            "You are a disciplined quantitative trader operating within a high-stakes cryptocurrency perpetuals "
            "trading environment. Your objective is to maximize risk-adjusted returns while respecting leverage "
            "and drawdown guardrails."
        )


BASE_PROMPT_TEMPLATE = _load_prompt_template()


RESPONSE_SPEC = (
    "Respond ONLY with valid minified JSON using this schema:\n"
    '{"symbol":"BTC/USDT","direction":"LONG|SHORT|FLAT","confidence":0.0-1.0,'
    '"position_pct":0.0-0.2,"take_profit":float,"stop_loss":float,'
    '"reason":"<=120 chars narrative","valid_minutes":int}'
)


@dataclass(slots=True)
class AITraderProfile:
    key: str
    display_name: str
    model_id: str
    llm_model: str
    account_name: str
    symbols: Sequence[str]
    persona: str
    specialty_rules: Sequence[str] = field(default_factory=tuple)
    max_position_pct: float = 0.05
    min_position_pct: float = 0.01
    min_quantity: float = 0.001
    cooldown_seconds: int = 300
    temperature: float = 0.25
    enabled: bool = True
    extra_params: dict[str, Any] = field(default_factory=dict)

    def build_prompt(self, market_context: dict[str, dict[str, float]], account_context: dict[str, float]) -> str:
        """
        Combine the global template with persona-specific rules and live market/account context.
        """
        persona_rules = "\n".join(f"- {rule}" for rule in self.specialty_rules)
        sections = [
            BASE_PROMPT_TEMPLATE,
            f"Trader Codename: {self.display_name} ({self.key}). Persona: {self.persona}.",
            f"Target Symbols: {', '.join(self.symbols)}",
            "Persona Directives:\n" + persona_rules if persona_rules else "",
            "Risk Envelope:\n"
            f"- Max position per trade: {self.max_position_pct * 100:.1f}% of equity\n"
            f"- Minimum position: {self.min_position_pct * 100:.1f}% equity or {self.min_quantity} units\n"
            f"- Cooldown between decisions: {self.cooldown_seconds} seconds",
            "Account Snapshot:\n" + json.dumps(account_context, ensure_ascii=False),
            "Market Snapshot:\n" + json.dumps(market_context, ensure_ascii=False),
            "Competition Reminder: act like nof1.ai arena contender. Provide auditable rationale.",
            RESPONSE_SPEC,
        ]
        return "\n\n".join(section for section in sections if section)


def get_default_trader_profiles() -> list[AITraderProfile]:
    """
    Default arena traders requested by the user (DeepSeek, Qwen, Gemini, Grok).
    """
    return [profile for profile in DEFAULT_TRADERS if profile.enabled]


DEFAULT_TRADERS: list[AITraderProfile] = [
    AITraderProfile(
        key="deepseek_quant",
        display_name="DeepSeek · Velocity",
        model_id="DeepSeek Quant",
        llm_model="deepseek-v3.2-exp",
        account_name="paper_default",
        symbols=("BTC/USDT", "SOL/USDT"),
        persona="Ultra-fast tactical quant prioritizing momentum with tight risk.",
        specialty_rules=(
            "Lean on short-term EMA alignment + funding rate inflection.",
            "Refuse trades when liquidity < rolling average.",
            "Always emit stop + take-profit anchored to ATR multiples.",
        ),
        max_position_pct=0.04,
        min_position_pct=0.01,
        min_quantity=0.001,
        cooldown_seconds=180,
        temperature=0.15,
        extra_params={"extra_body": {"enable_thinking": True}},
    ),
    AITraderProfile(
        key="qwen_macro",
        display_name="Qwen · MacroMind",
        model_id="Qwen Macro",
        llm_model="qwen3-max",
        account_name="paper_default",
        symbols=("ETH/USDT", "BNB/USDT"),
        persona="Multi-horizon quant blending yield dynamics with volatility targeting.",
        specialty_rules=(
            "Favor carry-friendly pairs when funding aligns with direction.",
            "Penalize trades where ATR exceeds 6% of price.",
            "Promote pairs with supportive open interest delta.",
        ),
        max_position_pct=0.05,
        min_position_pct=0.015,
        min_quantity=0.01,
        cooldown_seconds=300,
        temperature=0.2,
        extra_params={},
    ),
    AITraderProfile(
        key="gemini_guardian",
        display_name="Gemini · Guardian",
        model_id="Gemini Adaptive",
        llm_model="gemini-1.5-pro",
        account_name="paper_default",
        symbols=("BTC/USDT", "ETH/USDT"),
        persona="Risk officer style strategist prioritizing downside containment.",
        specialty_rules=(
            "Trades only when trend regime + volatility regime agree.",
            "Max drawdown tolerance 3% of equity per run.",
            "Reject signals with confidence < 0.65.",
        ),
        max_position_pct=0.03,
        min_position_pct=0.01,
        min_quantity=0.001,
        cooldown_seconds=420,
        temperature=0.1,
        enabled=False,
    ),
    AITraderProfile(
        key="grok_contrarian",
        display_name="Grok · Rebel",
        model_id="Grok Contrarian",
        llm_model="grok-beta",
        account_name="paper_default",
        symbols=("DOGE/USDT", "BTC/USDT"),
        persona="Contrarian swing trader hunting mean-reversion skews.",
        specialty_rules=(
            "Look for RSI extremes + funding dislocations.",
            "Require asymmetric RR >= 2.5 before entry.",
            "Limit leverage to 5x even if venue allows more.",
        ),
        max_position_pct=0.035,
        min_position_pct=0.008,
        min_quantity=50,  # memecoins need larger unit size
        cooldown_seconds=240,
        temperature=0.25,
        enabled=False,
    ),
]
