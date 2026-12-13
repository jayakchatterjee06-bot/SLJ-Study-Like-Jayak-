"""Gemini adapter (free tier in MVP1). Server-side only: the key never reaches the browser."""

import json
from typing import Any, Literal

from google import genai
from google.genai import errors, types

from app.config import Settings
from app.features.tutor.port import (
    AdapterReply,
    ApproachFeedback,
    Intent,
    TutorContext,
    TutorUnavailable,
)
from app.features.tutor.prompts import APPROACH, CLASSIFY, SYSTEM, VISUAL_HELP, context_block


class GeminiAdapter:
    mode: Literal["demo", "ai"] = "ai"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if not self._settings.gemini_key_configured or self._settings.gemini_api_key is None:
            raise TutorUnavailable("no API key configured")
        if self._client is None:
            self._client = genai.Client(
                api_key=self._settings.gemini_api_key.get_secret_value(),
                http_options=types.HttpOptions(
                    timeout=20_000, retry_options=types.HttpRetryOptions(attempts=1)
                ),
            )
        return self._client

    def _call(self, system: str, contents: str, schema: dict[str, Any]) -> dict[str, Any]:
        client = self._get_client()
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0.3,
            max_output_tokens=1024,
        )
        response = None
        last_error: Exception | None = None
        for model in (self._settings.gemini_model, self._settings.gemini_fallback_model):
            try:
                response = client.models.generate_content(
                    model=model, contents=contents, config=config
                )
                break
            except (errors.ServerError, errors.ClientError) as error:
                last_error = error
                if getattr(error, "code", 0) not in (429, 500, 503, 504):
                    break  # not a busy signal (for example a bad request): trying again won't help
            except Exception as error:  # network failures, timeouts
                last_error = error
        if response is None:
            code = getattr(last_error, "code", None) or type(last_error).__name__
            raise TutorUnavailable(f"provider error {code}") from last_error
        try:
            data = json.loads(response.text or "")
        except ValueError as error:
            raise TutorUnavailable("unreadable reply") from error
        if not isinstance(data, dict):
            raise TutorUnavailable("unreadable reply")
        return data

    def reply(self, message: str, intent: Intent, ctx: TutorContext) -> AdapterReply:
        data = self._call(
            SYSTEM.format(topic=ctx.topic) + "\n\n" + context_block(ctx),
            f"Learner message: {message}",
            {
                "type": "OBJECT",
                "properties": {
                    "in_scope": {"type": "BOOLEAN"},
                    "reply": {"type": "STRING"},
                    "visual": {
                        "type": "OBJECT",
                        "properties": {
                            "kind": {"type": "STRING", "enum": list(VISUAL_HELP)},
                            "n": {"type": "INTEGER"},
                            "base": {"type": "INTEGER"},
                            "m": {"type": "INTEGER"},
                            "k": {"type": "INTEGER"},
                        },
                    },
                },
                "required": ["in_scope", "reply"],
            },
        )
        try:
            suggestion = data.get("visual")
            return AdapterReply(
                text=str(data["reply"]).strip(),
                in_scope=bool(data["in_scope"]),
                visual=suggestion if isinstance(suggestion, dict) else None,
            )
        except KeyError as error:
            raise TutorUnavailable("unreadable reply") from error

    def in_scope(self, message: str, ctx: TutorContext) -> bool:
        data = self._call(
            CLASSIFY.format(topic=ctx.topic),
            f"Student message: {message}",
            {
                "type": "OBJECT",
                "properties": {"in_scope": {"type": "BOOLEAN"}},
                "required": ["in_scope"],
            },
        )
        return data.get("in_scope") is True

    def evaluate_approach(self, text: str, ctx: TutorContext) -> ApproachFeedback | None:
        data = self._call(
            APPROACH + "\n\n" + context_block(ctx),
            f"Student's plan: {text}",
            {
                "type": "OBJECT",
                "properties": {
                    "verdict": {"type": "STRING", "enum": ["sound", "partial", "wrong", "unclear"]},
                    "response": {"type": "STRING"},
                },
                "required": ["verdict", "response"],
            },
        )
        verdict = data.get("verdict")
        response = str(data.get("response", "")).strip()
        if verdict not in ("sound", "partial", "wrong", "unclear") or not response:
            raise TutorUnavailable("unreadable reply")
        return ApproachFeedback(verdict, response)
