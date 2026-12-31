"""OpenAI and Groq adapter. Server-side only: the key never reaches the browser.

Both providers speak the same chat-completions API, so one adapter serves both; only the address,
the key and the model names differ. It answers the same three requests as the Claude adapter (a
reply with an optional picture, the scope check, the plan check) with the prompts in prompts.py.
Replies are asked for in JSON mode and read here; scope, arithmetic and answer-leak checks still
run in code afterwards.
"""

import json
import re
from typing import Any, Literal

import httpx
from pydantic import SecretStr

from app.config import Settings
from app.features.tutor.port import (
    AdapterReply,
    ApproachFeedback,
    Intent,
    TutorContext,
    TutorUnavailable,
)
from app.features.tutor.prompts import APPROACH, CLASSIFY, SYSTEM, context_block

# OpenAI's reasoning models think before they answer. Short tutoring replies do not need that, so
# the least effort is asked for. Other models, and Groq, are sent no such setting.
_REASONING_MODEL = re.compile(r"^(?:gpt-5|o\d)")
_STOPPED_EARLY = ("length", "content_filter")


class ChatCompletionsAdapter:
    mode: Literal["demo", "ai"] = "ai"

    def __init__(
        self,
        provider: Literal["openai", "groq"],
        base_url: str,
        api_key: SecretStr | None,
        models: tuple[str, ...],
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.provider = provider
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        # The main model, then the one tried once if the main model is busy or unknown.
        self._models = tuple(dict.fromkeys(m for m in models if m))
        self._transport = transport
        self._client: httpx.Client | None = None
        self._no_effort: set[str] = set()  # models that refused the reasoning setting

    def _get_client(self) -> httpx.Client:
        key = self._api_key.get_secret_value().strip() if self._api_key else ""
        if not key:
            raise TutorUnavailable("no API key configured")
        if self._client is None:
            self._client = httpx.Client(
                base_url=self._base_url,
                headers={"Authorization": f"Bearer {key}"},
                timeout=30.0,
                transport=self._transport,
            )
        return self._client

    def _post(self, client: httpx.Client, body: dict[str, Any]) -> httpx.Response:
        response = client.post("/chat/completions", json=body)
        if (
            response.status_code == 400
            and "reasoning_effort" in body
            and "reasoning_effort" in response.text
        ):
            # This model does not take the setting: remember that and ask again without it.
            self._no_effort.add(str(body["model"]))
            body = {k: v for k, v in body.items() if k != "reasoning_effort"}
            response = client.post("/chat/completions", json=body)
        return response

    def _call(self, system: str, contents: str) -> dict[str, Any]:
        client = self._get_client()
        reason = "no model configured"
        for model in self._models:
            body: dict[str, Any] = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": contents},
                ],
                "response_format": {"type": "json_object"},
                "max_completion_tokens": 4096,
            }
            if (
                self.provider == "openai"
                and _REASONING_MODEL.match(model)
                and model not in self._no_effort
            ):
                body["reasoning_effort"] = "minimal"
            try:
                response = self._post(client, body)
            except httpx.HTTPError as error:
                reason = type(error).__name__  # unreachable or timed out: try the next model
                continue
            if response.status_code == 200:
                return self._read(response)
            reason = str(response.status_code)
            if response.status_code in (400, 401, 403):
                break  # a bad key or request: another model will not help
        raise TutorUnavailable(f"provider error {reason}")

    @staticmethod
    def _read(response: httpx.Response) -> dict[str, Any]:
        try:
            choice = response.json()["choices"][0]
            if choice.get("finish_reason") in _STOPPED_EARLY:
                raise TutorUnavailable(f"stopped: {choice['finish_reason']}")
            if choice["message"].get("refusal"):
                raise TutorUnavailable("stopped: refusal")
            data = json.loads(choice["message"]["content"] or "")
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
            raise TutorUnavailable("unreadable reply") from error
        if not isinstance(data, dict):
            raise TutorUnavailable("unreadable reply")
        return data

    def reply(self, message: str, intent: Intent, ctx: TutorContext) -> AdapterReply:
        data = self._call(
            SYSTEM.format(topic=ctx.topic) + "\n\n" + context_block(ctx),
            f"Learner message: {message}",
        )
        in_scope, text = data.get("in_scope"), data.get("reply")
        if not isinstance(in_scope, bool) or not isinstance(text, str):
            raise TutorUnavailable("unreadable reply")
        suggestion = data.get("visual")
        picture = (
            {str(key): value for key, value in suggestion.items() if value is not None}
            if isinstance(suggestion, dict)
            else None
        )
        return AdapterReply(text=text.strip(), in_scope=in_scope, visual=picture or None)

    def in_scope(self, message: str, ctx: TutorContext) -> bool:
        data = self._call(CLASSIFY.format(topic=ctx.topic), f"Student message: {message}")
        return data.get("in_scope") is True

    def evaluate_approach(self, text: str, ctx: TutorContext) -> ApproachFeedback | None:
        data = self._call(APPROACH + "\n\n" + context_block(ctx), f"Student's plan: {text}")
        verdict = data.get("verdict")
        response = str(data.get("response", "")).strip()
        if verdict not in ("sound", "partial", "wrong", "unclear") or not response:
            raise TutorUnavailable("unreadable reply")
        return ApproachFeedback(verdict, response)


def openai_adapter(
    settings: Settings, transport: httpx.BaseTransport | None = None
) -> ChatCompletionsAdapter:
    return ChatCompletionsAdapter(
        "openai",
        settings.openai_base_url,
        settings.openai_api_key,
        (settings.openai_model, settings.openai_fallback_model),
        transport,
    )


def groq_adapter(
    settings: Settings, transport: httpx.BaseTransport | None = None
) -> ChatCompletionsAdapter:
    return ChatCompletionsAdapter(
        "groq",
        settings.groq_base_url,
        settings.groq_api_key,
        (settings.groq_model, settings.groq_fallback_model),
        transport,
    )
