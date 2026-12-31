"""The one thing the engine asks of an AI model: text in, text out.

Quest Companion called an Anthropic-shaped client directly. Here the engine depends only on this
small interface, so SLJ's own provider adapters (Claude, OpenAI, Groq) can stand behind it and the
engine never knows which one is in use. Every caller must also work when no model is given.
"""

from typing import Protocol


class ModelError(Exception):
    """The model could not answer (no key, busy, unreadable reply). Callers fall back to the engine."""


class TextModel(Protocol):
    def complete(self, system: str, user: str, *, max_tokens: int = 700, json: bool = False) -> str:
        """One reply as plain text. `json` asks for a JSON object. Raises ModelError on failure."""
        ...
