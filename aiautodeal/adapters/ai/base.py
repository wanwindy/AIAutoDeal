"""
Base interface for AI model adapters.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, AsyncIterator


class AIMessage:
    """Standard message format for AI interactions."""

    def __init__(
        self,
        role: str,
        content: str,
        name: str | None = None,
        function_call: dict[str, Any] | None = None,
    ):
        self.role = role  # "system", "user", "assistant"
        self.content = content
        self.name = name
        self.function_call = function_call

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary format for API requests."""
        msg = {"role": self.role, "content": self.content}
        if self.name:
            msg["name"] = self.name
        if self.function_call:
            msg["function_call"] = self.function_call
        return msg


class AIResponse:
    """Standard response format from AI models."""

    def __init__(
        self,
        content: str,
        model: str,
        finish_reason: str | None = None,
        usage: dict[str, int] | None = None,
        raw: dict[str, Any] | None = None,
    ):
        self.content = content
        self.model = model
        self.finish_reason = finish_reason
        self.usage = usage or {}
        self.raw = raw or {}

    @property
    def prompt_tokens(self) -> int:
        """Number of tokens in the prompt."""
        return self.usage.get("prompt_tokens", 0)

    @property
    def completion_tokens(self) -> int:
        """Number of tokens in the completion."""
        return self.usage.get("completion_tokens", 0)

    @property
    def total_tokens(self) -> int:
        """Total number of tokens used."""
        return self.usage.get("total_tokens", 0)


class AIClient(ABC):
    """
    Abstract base class for AI model clients.

    All AI providers (OpenAI, Anthropic, NewAPI, etc.) should implement this interface.
    """

    @abstractmethod
    async def chat(
        self,
        messages: list[AIMessage],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> AIResponse:
        """
        Send a chat completion request.

        Args:
            messages: List of conversation messages
            model: Model name to use (overrides default)
            temperature: Sampling temperature (0.0 to 2.0)
            max_tokens: Maximum tokens to generate
            **kwargs: Additional provider-specific parameters

        Returns:
            AIResponse with the model's response
        """
        pass

    @abstractmethod
    async def stream_chat(
        self,
        messages: list[AIMessage],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        """
        Send a streaming chat completion request.

        Args:
            messages: List of conversation messages
            model: Model name to use (overrides default)
            temperature: Sampling temperature (0.0 to 2.0)
            max_tokens: Maximum tokens to generate
            **kwargs: Additional provider-specific parameters

        Yields:
            Chunks of the response content as they arrive
        """
        pass

    @abstractmethod
    async def list_models(self) -> list[str]:
        """
        List available models.

        Returns:
            List of model names available from this provider
        """
        pass

    @abstractmethod
    async def close(self) -> None:
        """Close the client and release resources."""
        pass

    async def __aenter__(self):
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()
