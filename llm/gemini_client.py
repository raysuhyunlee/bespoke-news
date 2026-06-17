from __future__ import annotations

import google.generativeai as genai

from .base import LLMClient


class GeminiClient(LLMClient):
    def __init__(self, api_key: str, model: str) -> None:
        super().__init__(api_key, model)
        genai.configure(api_key=api_key)
        self._model = genai.GenerativeModel(model)

    def complete(self, system: str, user: str) -> str:
        # Gemini has no separate system role; prepend it.
        resp = self._model.generate_content(f"{system}\n\n{user}")
        return (resp.text or "").strip()
