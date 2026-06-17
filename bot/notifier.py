"""Abstract notifier. Add a channel (Slack, etc.) by subclassing this."""

from __future__ import annotations

from abc import ABC, abstractmethod

from .fetcher import NewsItem


class Notifier(ABC):
    @abstractmethod
    async def publish(self, items: list[NewsItem]) -> None:
        """Post ranked items to the destination, in order."""
        raise NotImplementedError
