"""Tutor use case: scope check, adapter call, then output checks. All three must pass."""

import logging
from dataclasses import dataclass, field
from typing import Literal

from app.config import Settings
from app.features.tutor import facts
from app.features.tutor.gemini import GeminiAdapter
from app.features.tutor.mock import MockAdapter
from app.features.tutor.port import TutorContext, TutorPort, TutorUnavailable
from app.features.tutor.scope import Verdict, classify, detect_intent, refusal_text

logger = logging.getLogger("slj.tutor")
MAX_REPLY_CHARS = 700
UNAVAILABLE_TEXT = "The tutor isn't available right now. You can still use the hints and carry on."


@dataclass(frozen=True)
class TutorOutcome:
    reply: str
    mode: Literal["demo", "ai"]
    scope: Literal["in_scope", "refused"]
    refusal_kind: str | None = None
    degraded: bool = False
    checks: dict[str, str] = field(default_factory=dict)


def build_adapter(settings: Settings) -> TutorPort:
    if settings.tutor_provider == "gemini":
        return GeminiAdapter(settings)
    return MockAdapter()


def answer_question(message: str, ctx: TutorContext, adapter: TutorPort) -> TutorOutcome:
    verdict = classify(message)
    if verdict is not Verdict.IN_SCOPE:
        # Log only the kind, never the message text.
        logger.info("tutor_refusal kind=%s stage=pre", verdict.value)
        return TutorOutcome(
            refusal_text(verdict, ctx.topic), adapter.mode, "refused", verdict.value, False,
            {"pre": "refused"},
        )  # fmt: skip
    intent = detect_intent(message)
    try:
        draft = adapter.reply(message, intent, ctx)
    except TutorUnavailable as error:
        logger.warning("tutor_unavailable reason=%s", error)
        return TutorOutcome(UNAVAILABLE_TEXT, adapter.mode, "in_scope", None, True, {})
    if not draft.in_scope:
        logger.info("tutor_refusal kind=off_topic stage=post")
        return TutorOutcome(
            refusal_text(Verdict.OFF_TOPIC, ctx.topic), adapter.mode, "refused", "off_topic",
            False, {"pre": "ok", "post": "model_out_of_scope"},
        )  # fmt: skip
    text = draft.text.strip()
    checks = {"pre": "ok"}
    protected = ctx.item.protected_values() if ctx.item and not ctx.answer_allowed else set()
    if not text or len(text) > MAX_REPLY_CHARS:
        checks["post"] = "bad_length"
    elif facts.wrong_claims(text):
        checks["post"] = "wrong_arithmetic"
    elif facts.leaks_answer(text, protected):
        checks["post"] = "leaked_answer"
    else:
        checks["post"] = "ok"
    if checks["post"] != "ok":
        logger.warning("tutor_reply_replaced reason=%s", checks["post"])
        text = MockAdapter().reply(message, intent, ctx).text
    return TutorOutcome(text, adapter.mode, "in_scope", None, False, checks)
