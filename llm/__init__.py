"""LLM client factory. One config line switches providers."""

from __future__ import annotations

from .base import LLMClient


def make_client(provider: str, api_key: str, model: str) -> LLMClient:
    if provider == "anthropic":
        from .anthropic_client import AnthropicClient

        return AnthropicClient(api_key, model)
    if provider == "openai":
        from .openai_client import OpenAIClient

        return OpenAIClient(api_key, model)
    if provider == "gemini":
        from .gemini_client import GeminiClient

        return GeminiClient(api_key, model)
    raise ValueError(f"Unknown LLM provider: {provider}")


__all__ = ["LLMClient", "make_client"]
