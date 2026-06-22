"""DSPy LM configuration. One config line switches providers."""

from __future__ import annotations

import dspy

# provider -> LiteLLM model prefix (DSPy speaks LiteLLM under the hood)
_PREFIX = {
    "anthropic": "anthropic",
    "openai": "openai",
    "gemini": "gemini",
}


def configure_lm(provider: str, api_key: str, model: str) -> None:
    """Build a dspy.LM for the chosen provider and set it as the global LM."""
    prefix = _PREFIX.get(provider)
    if prefix is None:
        raise ValueError(f"Unknown LLM provider: {provider}")
    lm = dspy.LM(f"{prefix}/{model}", api_key=api_key)
    dspy.configure(lm=lm)


__all__ = ["configure_lm"]
