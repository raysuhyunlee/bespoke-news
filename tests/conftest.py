from datetime import datetime, timezone

from llm.base import LLMClient


class FakeLLM(LLMClient):
    """Returns a canned response; records the last prompt it received."""

    def __init__(self, response: str = "") -> None:
        super().__init__("test-key", "test-model")
        self.response = response
        self.last_user = None

    def complete(self, system: str, user: str) -> str:
        self.last_user = user
        return self.response


def now() -> datetime:
    return datetime.now(timezone.utc)
