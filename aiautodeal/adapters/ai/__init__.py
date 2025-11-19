"""
AI model adapters for trading signal generation and analysis.
"""

from aiautodeal.adapters.ai.base import AIClient, AIMessage, AIResponse
from aiautodeal.adapters.ai.newapi_client import (
    NewAPIClient,
    assistant_message,
    system_message,
    user_message,
)

__all__ = [
    "AIClient",
    "AIMessage",
    "AIResponse",
    "NewAPIClient",
    "system_message",
    "user_message",
    "assistant_message",
]
