"""Abstract LLM client. Providers implement `complete(system, user) -> str`."""

from __future__ import annotations

from abc import ABC, abstractmethod


class LLMClient(ABC):
    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    @abstractmethod
    def complete(self, system: str, user: str) -> str:
        """Single-turn completion. Returns raw assistant text."""
        raise NotImplementedError
