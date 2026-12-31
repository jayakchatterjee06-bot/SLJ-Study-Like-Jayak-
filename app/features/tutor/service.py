"""Tutor use cases: scope check, adapter call, then output checks. All of them must pass."""

import logging
import re
from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import Literal

from app.config import Settings
from app.features.curriculum.models import Note
from app.features.tutor import facts, visuals
from app.features.tutor.claude import ClaudeAdapter
from app.features.tutor.mock import MockAdapter
from app.features.tutor.notes import select_notes
from app.features.tutor.openai_compatible import groq_adapter, openai_adapter
from app.features.tutor.port import AdapterReply, TutorContext, TutorPort, TutorUnavailable
from app.features.tutor.scope import (
    Verdict,
    classify,
    detect_intent,
    refusal_text,
    reply_stays_on_topic,
)

logger = logging.getLogger("slj.tutor")
MAX_REPLY_CHARS = 900
QUESTION_VALIDITY = re.compile(
    r"(?:question|problem|sum)\b.{0,30}\b(?:wrong|flawed?|invalid|valid|trick\w*|possible|"
    r"impossible|make sense|right|correct|fine|ok(?:ay)?)\b"
    r"|\b(?:is|are) (?:this|it|that)\b.{0,20}\b(?:trick\w*|flawed?|invalid|impossible)\b"
    r"|\bsomething(?:'s| is)? wrong with\b",
    re.IGNORECASE,
)
VALIDITY_TEXT = (
    "Deciding whether the question itself is right is your job, and a good one. Read each "
    "number it gives you and ask whether it can really be so. If something looks wrong, press "
    '"Something\'s wrong with this question".'
)
RECALL_ASK = re.compile(
    r"\b(?:remind|remember|recall|earlier|before|previous|stored|forgot|forget|what (?:was|were)|"
    r"what did i)\b",
    re.IGNORECASE,
)
RECALL_TEXT = (
    "Try to bring it back first: think about the question where you found it. If it will not "
    'come, press "Remind me". That adds a small hint mark and is completely fine.'
)
UNAVAILABLE_TEXT = "The tutor isn't available right now. You can still use the hints and carry on."


@dataclass(frozen=True)
class TutorOutcome:
    reply: str
    mode: Literal["demo", "ai"]
    scope: Literal["in_scope", "refused"]
    refusal_kind: str | None = None
    degraded: bool = False
    checks: dict[str, str] = field(default_factory=dict)
    visual: dict[str, object] | None = None  # a picture that shows what the reply explains


def build_adapter(settings: Settings) -> TutorPort:
    if settings.tutor_provider == "claude":
        return ClaudeAdapter(settings)
    if settings.tutor_provider == "openai":
        return openai_adapter(settings)
    if settings.tutor_provider == "groq":
        return groq_adapter(settings)
    return MockAdapter()


def _refusal(
    verdict: Verdict, ctx: TutorContext, adapter: TutorPort, checks: dict[str, str]
) -> TutorOutcome:
    logger.info("tutor_refusal kind=%s", verdict.value)  # kind only, never the message text
    kind = "off_topic" if verdict is Verdict.AMBIGUOUS else verdict.value
    return TutorOutcome(
        refusal_text(verdict, ctx.topic), adapter.mode, "refused", kind, False, checks
    )


def _degraded(ctx: TutorContext, adapter: TutorPort) -> TutorOutcome:
    """The provider is unavailable. If an authored note answers the question, show it."""
    if ctx.notes:
        text = f"The tutor is resting, but here is what the study notes say. {ctx.notes[0].text}"
        return TutorOutcome(text, adapter.mode, "in_scope", None, True, {"source": "notes"})
    return TutorOutcome(UNAVAILABLE_TEXT, adapter.mode, "in_scope", None, True, {})


def answer_question(
    message: str,
    ctx: TutorContext,
    adapter: TutorPort,
    notes: list[Note] | None = None,
    lesson_id: str | None = None,
) -> TutorOutcome:
    ctx = replace(ctx, notes=select_notes(message, notes or [], lesson_id))
    verdict = classify(message)
    checks = {"pre": "ok"}
    if verdict is Verdict.AMBIGUOUS:
        try:
            verdict = Verdict.IN_SCOPE if adapter.in_scope(message, ctx) else Verdict.AMBIGUOUS
        except TutorUnavailable as error:
            logger.warning("tutor_unavailable reason=%s stage=scope", error)
            # Scope was not confirmed, so do not offer notes: they may not fit the question.
            return TutorOutcome(UNAVAILABLE_TEXT, adapter.mode, "in_scope", None, True, {})
        checks["pre"] = "classifier"
    if verdict is not Verdict.IN_SCOPE:
        return _refusal(verdict, ctx, adapter, {"pre": "refused"})
    intent = detect_intent(message)
    if ctx.item is not None and not ctx.answer_allowed and QUESTION_VALIDITY.search(message):
        # Every question gets the same answer to "is this question wrong?", so the tutor never
        # gives a flawed question away. The learner can use the flag button to find out.
        return TutorOutcome(VALIDITY_TEXT, adapter.mode, "in_scope", None, False, {"pre": "ok"})
    if ctx.hidden_values and not ctx.answer_allowed and RECALL_ASK.search(message):
        # The remembered value is for the learner to recall, or to ask for with the reminder.
        return TutorOutcome(RECALL_TEXT, adapter.mode, "in_scope", None, False, {"pre": "ok"})
    try:
        draft = adapter.reply(message, intent, ctx)
    except TutorUnavailable as error:
        logger.warning("tutor_unavailable reason=%s", error)
        return _degraded(ctx, adapter)
    if not draft.in_scope:
        return _refusal(Verdict.OFF_TOPIC, ctx, adapter, {**checks, "post": "model_out_of_scope"})
    text = draft.text.strip()
    protected = ctx.item.protected_values() if ctx.item and not ctx.answer_allowed else set()
    if not ctx.answer_allowed:
        protected = protected | set(ctx.hidden_values)
    if not text or len(text) > MAX_REPLY_CHARS:
        checks["post"] = "bad_length"
    elif facts.wrong_claims(text):
        checks["post"] = "wrong_arithmetic"
    elif facts.leaks_answer(text, protected):
        checks["post"] = "leaked_answer"
    elif not reply_stays_on_topic(text):
        checks["post"] = "reply_off_topic"
    else:
        checks["post"] = "ok"
    if checks["post"] != "ok":
        logger.warning("tutor_reply_replaced reason=%s", checks["post"])
        if ctx.notes:
            text = f"{ctx.notes[0].text} Does that help with the question you are on?"
            checks["source"] = "notes"
        else:
            text = MockAdapter().reply(message, intent, ctx).text
    picture = pick_visual(message, text, intent.numbers, ctx, draft)
    return TutorOutcome(text, adapter.mode, "in_scope", None, False, checks, picture)


def pick_visual(
    message: str, reply: str, numbers: tuple[Decimal, ...], ctx: TutorContext, draft: AdapterReply
) -> dict[str, object] | None:
    """The picture that goes with a reply: the model's suggestion if it is valid, else one chosen by
    plain rules. It never shows a number the learner is still working out."""
    if not ctx.visual_kinds:
        return None
    fallback = ctx.item.focus_n if ctx.item and ctx.item.focus_n else ctx.current_n
    by_rules = visuals.rule_based(
        message, reply, numbers, ctx.visual_kinds, fallback, f"{ctx.topic} {ctx.lesson_id}",
        ctx.item.prompt if ctx.item else "",
    )  # fmt: skip
    # A question that names one of these ideas is drawn as it asks, whatever the model suggests.
    picture: visuals.Visual | None
    if by_rules is not None and by_rules.kind in visuals.NAMED_BY_THE_QUESTION:
        picture = by_rules
    else:
        suggested = _from_suggestion(draft.visual, ctx.visual_kinds)
        asked = visuals.numbers_asked(message)
        if suggested is not None and asked and not visuals.shown_numbers(suggested) & asked:
            suggested = None  # the model drew other numbers than the ones the learner asked about
        picture = suggested or by_rules
    asked_numbers = visuals.numbers_asked(message)
    if picture is not None and asked_numbers and not visuals.shown_numbers(picture) & asked_numbers:
        return None  # words only, rather than a picture about other numbers than the question's
    if picture is None:
        return None
    protected = set()
    if ctx.item and not ctx.answer_allowed:
        protected = ctx.item.protected_values() | set(ctx.hidden_values)
    safe = visuals.keep_the_answer_private(picture, protected)
    return safe.as_dict() if safe else None


def _from_suggestion(
    suggestion: dict[str, object] | None, allowed: frozenset[str]
) -> visuals.Visual | None:
    if not suggestion or suggestion.get("kind") not in allowed:
        return None
    kind = str(suggestion["kind"])
    wanted = visuals.RANGES.get(kind, {})
    params: dict[str, int] = {}
    for key in wanted:
        value = suggestion.get(key)
        if not isinstance(value, int | float) or isinstance(value, bool):
            return None
        params[key] = int(value)
    return visuals.build(kind, params)


@dataclass(frozen=True)
class ApproachOutcome:
    verdict: str
    response: str
    evaluated: bool
    degraded: bool = False


def evaluate_typed_approach(text: str, ctx: TutorContext, adapter: TutorPort) -> ApproachOutcome:
    """React to how the learner plans to solve the current question (typed in their own words)."""
    verdict = classify(text)
    if verdict in (Verdict.ROLE_CHANGE, Verdict.INAPPROPRIATE, Verdict.SELF_HARM, Verdict.EMPTY,
                   Verdict.TOO_LONG, Verdict.OFF_TOPIC):  # fmt: skip
        return ApproachOutcome("unclear", refusal_text(verdict, ctx.topic), False)
    try:
        feedback = adapter.evaluate_approach(text, ctx)
    except TutorUnavailable as error:
        logger.warning("approach_unavailable reason=%s", error)
        return ApproachOutcome("unclear", UNAVAILABLE_TEXT, False, True)
    if feedback is None:
        return ApproachOutcome(
            "unclear",
            "Thanks for telling me. Go ahead and try it. Only the AI tutor can review typed "
            "plans, so pick one of the options to see a comparison.",
            False,
        )
    protected = ctx.item.protected_values() if ctx.item else set()
    reply = feedback.response
    if (facts.wrong_claims(reply) or facts.leaks_answer(reply, protected)
            or len(reply) > MAX_REPLY_CHARS or not reply_stays_on_topic(reply)):  # fmt: skip
        best = ctx.item.thinking.best_method if ctx.item and ctx.item.thinking else ""
        return ApproachOutcome(
            "unclear", f"Thanks for sharing your plan. One good way to think about it: {best}", True
        )
    return ApproachOutcome(feedback.verdict, reply, True)
