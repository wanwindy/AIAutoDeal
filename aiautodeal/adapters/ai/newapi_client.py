"""
NewAPI client adapter - OpenAI-compatible API interface.

NewAPI provides a unified interface for multiple AI models (OpenAI, Anthropic, etc.)
using the OpenAI Chat Completion API format.

Documentation: https://docs.newapi.pro/
"""

from __future__ import annotations

import logging
from typing import Any, AsyncIterator

import httpx

from aiautodeal.adapters.ai.base import AIClient, AIMessage, AIResponse
from aiautodeal.config import settings

logger = logging.getLogger(__name__)


class NewAPIClient(AIClient):
    """
    NewAPI client using OpenAI-compatible chat completion API.

    Configuration:
        - API Key: AI_NEWAPI_API_KEY environment variable
        - Base URL: AI_NEWAPI_BASE_URL (default: https://newapi.letuzhixing.com/v1)
        - User ID: AI_NEWAPI_USER_ID (optional, for user-specific model access)
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        user_id: str | None = None,
        timeout: float = 30.0,
    ):
        """
        Initialize NewAPI client.

        Args:
            api_key: API key (defaults to settings.ai.newapi_api_key)
            base_url: Base URL (defaults to settings.ai.newapi_base_url)
            user_id: User ID for model filtering (defaults to settings.ai.newapi_user_id)
            timeout: Request timeout in seconds
        """
        self.api_key = api_key or settings.ai.newapi_api_key
        self.base_url = (base_url or settings.ai.newapi_base_url).rstrip("/")
        self.user_id = user_id or settings.ai.newapi_user_id
        self.timeout = timeout

        if not self.api_key:
            raise ValueError("NewAPI API key is required (set AI_NEWAPI_API_KEY)")
        try:
            self.api_key.encode("ascii")
        except UnicodeEncodeError as exc:
            raise ValueError(
                "NewAPI API key contains non-ASCII characters. "
                "Please replace placeholder text（例如中文提示）为真实 DashScope 密钥。"
            ) from exc

        # Initialize HTTP client
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        if self.user_id:
            headers["New-Api-User"] = self.user_id

        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            timeout=timeout,
        )

        logger.info(
            "NewAPIClient initialized: base_url=%s user_id=%s",
            self.base_url,
            self.user_id or "None",
        )

    async def chat(
        self,
        messages: list[AIMessage],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> AIResponse:
        """
        Send a chat completion request to NewAPI.

        Args:
            messages: List of conversation messages
            model: Model name (defaults to settings.ai.model_name)
            temperature: Sampling temperature (defaults to settings.ai.temperature)
            max_tokens: Maximum tokens (defaults to settings.ai.max_tokens)
            **kwargs: Additional parameters (top_p, frequency_penalty, etc.)

        Returns:
            AIResponse with the model's response

        Raises:
            httpx.HTTPStatusError: If API returns an error status
            httpx.TimeoutException: If request times out
        """
        # Build request payload
        payload: dict[str, Any] = {
            "model": model or settings.ai.model_name,
            "messages": [msg.to_dict() for msg in messages],
            "temperature": temperature if temperature is not None else settings.ai.temperature,
            "max_tokens": max_tokens or settings.ai.max_tokens,
            "stream": False,
        }
        payload.update(kwargs)

        logger.debug(
            "Sending chat request: model=%s messages=%d tokens=%d",
            payload["model"],
            len(messages),
            payload["max_tokens"],
        )

        # Send request
        try:
            response = await self._client.post("/chat/completions", json=payload)
            response.raise_for_status()
            data = response.json()

            # Extract response content
            choice = data["choices"][0]
            content = choice["message"]["content"]
            finish_reason = choice.get("finish_reason")

            logger.info(
                "Chat completed: model=%s tokens=%d/%d/%d finish=%s",
                data["model"],
                data["usage"].get("prompt_tokens", 0),
                data["usage"].get("completion_tokens", 0),
                data["usage"].get("total_tokens", 0),
                finish_reason,
            )

            return AIResponse(
                content=content,
                model=data["model"],
                finish_reason=finish_reason,
                usage=data.get("usage", {}),
                raw=data,
            )

        except httpx.HTTPStatusError as e:
            logger.error(
                "NewAPI request failed: status=%d response=%s",
                e.response.status_code,
                e.response.text,
            )
            raise
        except Exception as e:
            logger.error("NewAPI request error: %s", e, exc_info=True)
            raise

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
            model: Model name (defaults to settings.ai.model_name)
            temperature: Sampling temperature
            max_tokens: Maximum tokens
            **kwargs: Additional parameters

        Yields:
            Chunks of the response content as they arrive
        """
        # Build request payload
        payload: dict[str, Any] = {
            "model": model or settings.ai.model_name,
            "messages": [msg.to_dict() for msg in messages],
            "temperature": temperature if temperature is not None else settings.ai.temperature,
            "max_tokens": max_tokens or settings.ai.max_tokens,
            "stream": True,
        }
        payload.update(kwargs)

        logger.debug("Sending streaming chat request: model=%s", payload["model"])

        # Send streaming request
        async with self._client.stream("POST", "/chat/completions", json=payload) as response:
            response.raise_for_status()

            async for line in response.aiter_lines():
                if not line or line.strip() == "":
                    continue

                # Skip "data: " prefix
                if line.startswith("data: "):
                    line = line[6:]

                # Check for end marker
                if line.strip() == "[DONE]":
                    break

                # Parse JSON chunk
                try:
                    import json

                    data = json.loads(line)
                    delta = data["choices"][0]["delta"]

                    # Yield content if present
                    if "content" in delta:
                        yield delta["content"]

                except json.JSONDecodeError:
                    logger.warning("Failed to parse streaming chunk: %s", line)
                    continue
                except (KeyError, IndexError) as e:
                    logger.warning("Unexpected streaming response format: %s", e)
                    continue

    async def list_models(self) -> list[str]:
        """
        List available models from NewAPI.

        Returns:
            List of model names

        Note:
            NewAPI uses the standard OpenAI /v1/models endpoint.
            If a user_id is configured, only models accessible to that user are returned.
        """
        try:
            response = await self._client.get("/models")
            response.raise_for_status()
            data = response.json()

            # Extract model IDs
            models = [model["id"] for model in data.get("data", [])]

            logger.info("Retrieved %d models from NewAPI", len(models))
            return models

        except httpx.HTTPStatusError as e:
            logger.error(
                "Failed to list models: status=%d response=%s",
                e.response.status_code,
                e.response.text,
            )
            return []
        except Exception as e:
            logger.error("Error listing models: %s", e)
            return []

    async def close(self) -> None:
        """Close the HTTP client."""
        await self._client.aclose()
        logger.debug("NewAPIClient closed")


# Convenience function for creating messages
def system_message(content: str) -> AIMessage:
    """Create a system message."""
    return AIMessage(role="system", content=content)


def user_message(content: str) -> AIMessage:
    """Create a user message."""
    return AIMessage(role="user", content=content)


def assistant_message(content: str) -> AIMessage:
    """Create an assistant message."""
    return AIMessage(role="assistant", content=content)
