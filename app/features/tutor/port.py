"""Tutor port: the provider-neutral interface. Adapters (mock, Gemini, later Claude/OpenAI)
implement it; nothing else in the app knows which provider is in use."""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal, Protocol

from app.features.curriculum.models import AssessmentItem, Note


class TutorUnavailable(Exception):
    """The provider cannot answer now (rate limit, outage, no key). Not a lesson error."""


@dataclass(frozen=True)
class AttemptSummary:
    item_id: str
    correct: bool
    hints_used: int
    misconception_tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class Turn:
    role: Literal["learner", "tutor"]
    text: str


@dataclass(frozen=True)
class TutorContext:
    topic: str  # what the tutor helps with right now: the lesson, or the chapter
    objective: str
    mental_model: str
    screen: str
    stage: str | None
    item: AssessmentItem | None
    hints_used: int
    answer_allowed: bool
    current_n: int | None
    recent_attempts: tuple[AttemptSummary, ...] = ()
    history: tuple[Turn, ...] = ()
    notes: tuple[Note, ...] = ()  # authored notes matched to the question: the source of truth
    lesson_id: str = ""  # the lesson on screen, if any
    hidden_values: tuple[str, ...] = ()  # remembered values the tutor must not state
    visual_kinds: frozenset[str] = frozenset()  # pictures this chapter and level can show
    chapter: str = ""  # the wider chapter; closely related questions from it are in scope
    learner_state: str = (
        ""  # mastery of this lesson: new, exploring, developing, proficient, retained
    )
    learner_note: str = ""  # a short plain summary of how it is going (repeated mix-ups, hints)


@dataclass(frozen=True)
class Intent:
    wants_answer: bool = False
    uncertain: bool = False
    asks_why: bool = False
    numbers: tuple[Decimal, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class AdapterReply:
    text: str
    in_scope: bool = True  # the model's own scope judgement; checked again by code
    # The picture the model suggests: {"kind": ..., "n": ..., "base": ..., "m": ..., "k": ...}.
    # Only a suggestion: code checks the kind and the numbers before anything is shown.
    visual: dict[str, object] | None = None


@dataclass(frozen=True)
class ApproachFeedback:
    verdict: Literal["sound", "partial", "wrong", "unclear"]
    response: str


class TutorPort(Protocol):
    mode: Literal["demo", "ai"]

    def reply(self, message: str, intent: Intent, ctx: TutorContext) -> AdapterReply: ...

    def in_scope(self, message: str, ctx: TutorContext) -> bool:
        """Judge a message the code rules could not place. Must be conservative."""
        ...

    def evaluate_approach(self, text: str, ctx: TutorContext) -> ApproachFeedback | None:
        """React to how a learner plans to solve the current question, or None if unsupported."""
        ...
