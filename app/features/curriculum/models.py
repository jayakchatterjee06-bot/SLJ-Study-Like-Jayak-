"""Content schema for authored curriculum content (spec: "Content model").

Content is versioned data, kept outside the app code. These models validate it and reject
incomplete concepts (every concept needs objectives, prerequisites, a mental model, an
interactive model, misconceptions, practice items with hints, and a transfer question).
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

LOOP_STAGES = ("explore", "predict", "interact", "explain", "apply", "reflect")

ItemRole = Literal["lesson_predict", "lesson_apply", "practice"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Misconception(_Strict):
    id: str
    summary: str


class MisconceptionRule(_Strict):
    """A deterministic rule that recognises a known wrong numeric answer."""

    tag: str
    kind: Literal["double", "half", "literal"]
    base: Decimal | None = None  # double: base * 2; half: base / 2
    values: list[Decimal] = Field(default_factory=list)  # literal wrong answers
    feedback: str
    visual: Literal["none", "square_vs_double"] = "none"

    @model_validator(mode="after")
    def _check_shape(self) -> Self:
        if self.kind in ("double", "half") and self.base is None:
            raise ValueError(f"rule {self.tag!r}: kind {self.kind!r} needs a base")
        if self.kind == "literal" and not self.values:
            raise ValueError(f"rule {self.tag!r}: kind 'literal' needs values")
        return self

    def wrong_answers(self) -> list[Decimal]:
        if self.kind == "double" and self.base is not None:
            return [self.base * 2]
        if self.kind == "half" and self.base is not None:
            return [self.base / 2]
        return list(self.values)


class Option(_Strict):
    id: str
    text: str
    misconception_tag: str | None = None
    feedback: str | None = None


class Approach(_Strict):
    """One way a learner might plan to solve a question, with an authored reply."""

    id: str
    text: str
    verdict: Literal["sound", "partial", "wrong"]
    response: str


class Thinking(_Strict):
    """Optional 'how are you thinking about this?' prompt shown before answering."""

    prompt: str
    approaches: list[Approach] = Field(min_length=2, max_length=4)
    best_method: str


class Note(_Strict):
    """Authored study note. The tutor treats notes as the source of truth for explanations."""

    id: str
    title: str
    keywords: list[str] = Field(min_length=1)
    text: str
    check: list[str] = Field(default_factory=list)  # arithmetic facts, verified in tests


class AssessmentItem(_Strict):
    id: str
    role: ItemRole
    group: Literal["lesson", "warmup", "patterns", "roots"] = "lesson"
    type: Literal["numeric", "multiple_choice"]
    prompt: str
    difficulty: int = Field(ge=1, le=3)
    focus_n: int | None = Field(default=None, ge=1, le=15)  # grid size the tutor can refer to
    answer: Decimal | None = None
    options: list[Option] = Field(default_factory=list)
    correct_option: str | None = None
    misconceptions: list[MisconceptionRule] = Field(default_factory=list)
    hints: list[str] = Field(min_length=2)
    correct_explanation: str
    idea: str  # explains the idea WITHOUT stating the answer; shown after a wrong try
    intuition: str  # full explanation; shown once the question is resolved
    solution: str
    thinking: Thinking | None = None
    check: list[str] = Field(default_factory=list)  # arithmetic facts, verified in tests

    @model_validator(mode="after")
    def _check_shape(self) -> Self:
        if self.type == "numeric":
            if self.answer is None:
                raise ValueError(f"item {self.id!r}: numeric item needs an answer")
            if self.options or self.correct_option:
                raise ValueError(f"item {self.id!r}: numeric item must not have options")
        else:
            ids = [o.id for o in self.options]
            if len(ids) < 3 or len(set(ids)) != len(ids):
                raise ValueError(f"item {self.id!r}: needs 3+ options with unique ids")
            if self.correct_option not in ids:
                raise ValueError(f"item {self.id!r}: correct_option is not one of the options")
            if self.answer is not None or self.misconceptions:
                raise ValueError(f"item {self.id!r}: choice items use option tags, not rules")
        texts = [("a hint", h) for h in self.hints] + [("the idea text", self.idea)]
        if self.thinking:
            texts += [("a thinking reply", a.response) for a in self.thinking.approaches]
            texts.append(("the best method text", self.thinking.best_method))
        for label, text in texts:
            if self.protected_values() & _numbers_in(text):
                raise ValueError(f"item {self.id!r}: {label} states the final answer")
        return self

    def protected_values(self) -> set[str]:
        """Numbers the tutor and hints must not state before the answer is allowed."""
        if self.type == "numeric" and self.answer is not None:
            return {_plain(self.answer)}
        for option in self.options:
            if option.id == self.correct_option and re.fullmatch(r"\d+", option.text.strip()):
                return {option.text.strip()}
        return set()


def _plain(value: Decimal) -> str:
    text = format(value.normalize(), "f")
    return text


def _numbers_in(text: str) -> set[str]:
    return set(re.findall(r"(?<![\d.])\d+(?:\.\d+)?(?!\d)(?!\.\d)", text))


class LessonStage(_Strict):
    id: Literal["explore", "predict", "interact", "explain", "apply", "reflect"]
    title: str
    instruction: str
    detail: str = ""


class Concept(_Strict):
    id: str
    title: str
    objectives: list[str] = Field(min_length=2)
    prerequisites: list[str] = Field(min_length=1)
    mental_model: str
    interactive_model_id: str
    misconceptions: list[Misconception] = Field(min_length=1)
    difficulty: int = Field(ge=1, le=3)
    version: str
    author_status: Literal["draft", "reviewed"]
    ncert_reference: str
    items: list[AssessmentItem]
    stages: list[LessonStage]
    notes: list[Note] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_concept(self) -> Self:
        if tuple(stage.id for stage in self.stages) != LOOP_STAGES:
            raise ValueError(
                "stages must follow Explore, Predict, Interact, Explain, Apply, Reflect"
            )
        roles = [item.role for item in self.items]
        if roles.count("lesson_predict") != 1 or roles.count("lesson_apply") != 1:
            raise ValueError("need exactly one predict item and one transfer (apply) item")
        if roles.count("practice") < 4:
            raise ValueError("need at least 4 practice items")
        ids = [item.id for item in self.items]
        if len(set(ids)) != len(ids):
            raise ValueError("item ids must be unique")
        known = {m.id for m in self.misconceptions}
        for item in self.items:
            tags = [r.tag for r in item.misconceptions] + [
                o.misconception_tag for o in item.options if o.misconception_tag
            ]
            unknown = set(tags) - known
            if unknown:
                raise ValueError(f"item {item.id!r} uses undeclared misconceptions {unknown}")
        return self

    def item(self, item_id: str) -> AssessmentItem | None:
        return next((i for i in self.items if i.id == item_id), None)


class ContentPack(_Strict):
    """One curriculum slice: board, grade, subject, chapter and a concept."""

    curriculum: dict[str, str]
    grade: dict[str, str]
    subject: str
    chapter: str
    concept: Concept
