"""Claude adapter (Anthropic API). Server-side only: the key never reaches the browser.

It answers the same three requests as the Gemini adapter (a reply with an optional picture, the
scope check, the plan check) with the same prompts. Replies come back as schema-checked JSON
(structured outputs). Scope, arithmetic and answer-leak checks still run in code afterwards.
"""

import json
from typing import Any, Literal

import anthropic

from app.config import Settings
from app.features.tutor.port import (
    AdapterReply,
    ApproachFeedback,
    Intent,
    TutorContext,
    TutorUnavailable,
)
from app.features.tutor.prompts import APPROACH, CLASSIFY, SYSTEM, VISUAL_HELP, context_block

_NULLABLE_INT: dict[str, Any] = {"anyOf": [{"type": "integer"}, {"type": "null"}]}
_VISUAL_SCHEMA: dict[str, Any] = {
    "anyOf": [
        {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": list(VISUAL_HELP)},
                "n": _NULLABLE_INT,
                "base": _NULLABLE_INT,
                "m": _NULLABLE_INT,
                "k": _NULLABLE_INT,
                "a": _NULLABLE_INT,
                "b": _NULLABLE_INT,
            },
            "required": ["kind", "n", "base", "m", "k", "a", "b"],
            "additionalProperties": False,
        },
        {"type": "null"},
    ]
}
_REPLY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "in_scope": {"type": "boolean"},
        "reply": {"type": "string"},
        "visual": _VISUAL_SCHEMA,
    },
    "required": ["in_scope", "reply", "visual"],
    "additionalProperties": False,
}
_SCOPE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"in_scope": {"type": "boolean"}},
    "required": ["in_scope"],
    "additionalProperties": False,
}
_APPROACH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["sound", "partial", "wrong", "unclear"]},
        "response": {"type": "string"},
    },
    "required": ["verdict", "response"],
    "additionalProperties": False,
}


class ClaudeAdapter:
    mode: Literal["demo", "ai"] = "ai"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: anthropic.Anthropic | None = None

    def _get_client(self) -> anthropic.Anthropic:
        if not self._settings.claude_key_configured or self._settings.anthropic_api_key is None:
            raise TutorUnavailable("no API key configured")
        if self._client is None:
            # The SDK retries once by itself; a second model is tried below if the first is busy.
            self._client = anthropic.Anthropic(
                api_key=self._settings.anthropic_api_key.get_secret_value(),
                timeout=30.0,
                max_retries=1,
            )
        return self._client

    def _call(self, system: str, contents: str, schema: dict[str, Any]) -> dict[str, Any]:
        client = self._get_client()
        response = None
        last_error: Exception | None = None
        for model in (self._settings.anthropic_model, self._settings.anthropic_fallback_model):
            try:
                response = client.messages.create(
                    model=model,
                    max_tokens=4096,
                    system=system,
                    messages=[{"role": "user", "content": contents}],
                    # Short tutoring replies do not need deep thinking: low effort keeps them quick.
                    output_config={
                        "effort": "low",
                        "format": {"type": "json_schema", "schema": schema},
                    },
                )
                break
            except anthropic.AuthenticationError as error:
                raise TutorUnavailable("provider error 401") from error
            except anthropic.BadRequestError as error:
                raise TutorUnavailable("provider error 400") from error
            except (anthropic.RateLimitError, anthropic.APIConnectionError) as error:
                last_error = error  # busy or unreachable: try the next model once
            except anthropic.APIStatusError as error:
                last_error = error
                if error.status_code < 500:
                    break  # not a busy signal: trying again will not help
        if response is None:
            code = getattr(last_error, "status_code", None) or type(last_error).__name__
            raise TutorUnavailable(f"provider error {code}") from last_error
        if response.stop_reason in ("refusal", "max_tokens"):
            raise TutorUnavailable(f"stopped: {response.stop_reason}")
        text = "".join(block.text for block in response.content if block.type == "text")
        try:
            data = json.loads(text)
        except ValueError as error:
            raise TutorUnavailable("unreadable reply") from error
        if not isinstance(data, dict):
            raise TutorUnavailable("unreadable reply")
        return data

    def reply(self, message: str, intent: Intent, ctx: TutorContext) -> AdapterReply:
        data = self._call(
            SYSTEM.format(topic=ctx.topic) + "\n\n" + context_block(ctx),
            f"Learner message: {message}",
            _REPLY_SCHEMA,
        )
        try:
            suggestion = data.get("visual")
            picture = (
                {key: value for key, value in suggestion.items() if value is not None}
                if isinstance(suggestion, dict)
                else None
            )
            return AdapterReply(
                text=str(data["reply"]).strip(),
                in_scope=bool(data["in_scope"]),
                visual=picture,
            )
        except KeyError as error:
            raise TutorUnavailable("unreadable reply") from error

    def in_scope(self, message: str, ctx: TutorContext) -> bool:
        data = self._call(
            CLASSIFY.format(topic=ctx.topic), f"Student message: {message}", _SCOPE_SCHEMA
        )
        return data.get("in_scope") is True

    def evaluate_approach(self, text: str, ctx: TutorContext) -> ApproachFeedback | None:
        data = self._call(
            APPROACH + "\n\n" + context_block(ctx), f"Student's plan: {text}", _APPROACH_SCHEMA
        )
        verdict = data.get("verdict")
        response = str(data.get("response", "")).strip()
        if verdict not in ("sound", "partial", "wrong", "unclear") or not response:
            raise TutorUnavailable("unreadable reply")
        return ApproachFeedback(verdict, response)
