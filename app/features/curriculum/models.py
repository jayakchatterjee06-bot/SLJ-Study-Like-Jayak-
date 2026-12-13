"""Content schema for authored curriculum content (spec: "Content model").

Content is versioned data, kept outside the app code. These models validate it and reject
incomplete concepts (every concept needs objectives, prerequisites, a mental model, an
interactive model, misconceptions, practice items with hints, and a transfer question).
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

LOOP_STAGES = ("explore", "predict", "interact", "explain", "apply", "reflect")

# "prerequisite" items belong to a skill (see PrerequisiteSkill), not to a lesson: they check, and
# then practise, what a lesson takes for granted. Regular practice sets never include them.
ItemRole = Literal["lesson_predict", "lesson_apply", "practice", "prerequisite"]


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
    verdict: Literal["sound", "partial", "wrong", "unclear"]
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
    keywords: list[str] = Field(min_length=1)  # phrases; longer phrases count for more
    patterns: list[str] = Field(default_factory=list)  # regular expressions, for symbols
    lessons: list[str] = Field(default_factory=list)  # lessons this note belongs to
    text: str
    check: list[str] = Field(default_factory=list)  # arithmetic facts, verified in tests

    @model_validator(mode="after")
    def _patterns_compile(self) -> Self:
        for pattern in self.patterns:
            try:
                re.compile(pattern)
            except re.error as error:
                raise ValueError(f"note {self.id!r}: bad pattern {pattern!r}") from error
        return self


class Illustration(_Strict):
    """A picture drawn by the app from a few numbers (so it can never disagree with the text)."""

    type: Literal[
        "square_tiles",
        "odd_sum",
        "factor_tree",
        "pairs",
        "number_line",
        "cube_stack",
        "power_ladder",
    ]
    n: int = Field(ge=1, le=100000)
    caption: str


class Flaw(_Strict):
    """The hidden catch of an intentionally invalid question. Always authored and verified."""

    catch: str  # what is wrong with the question, said kindly
    repair: str  # a valid version of the question, or what would make it work
    illustration: Illustration | None = None
    # Regular expressions: a typed thought that matches one of these has named the catch.
    noticing: list[str] = Field(default_factory=list)
    # Regular expressions for what the catch is about. A typed thought counts as spotting it
    # when one of these sits right next to a plain objection ("can't", "don't agree", ...).
    topic: list[str] = Field(default_factory=list)
    check: list[str] = Field(default_factory=list)  # arithmetic facts, verified in tests

    @model_validator(mode="after")
    def _patterns_compile(self) -> Self:
        for pattern in [*self.noticing, *self.topic]:
            try:
                re.compile(pattern)
            except re.error as error:
                raise ValueError(f"bad noticing pattern {pattern!r}") from error
        return self


class AssessmentItem(_Strict):
    id: str
    role: ItemRole
    # The lesson that teaches this item (built or planned). For a "prerequisite" item: its skill id.
    group: str
    # core: the main questions. near: an easier variant of the same idea (for a learner who is
    # struggling). transfer: the idea in a new setting (for a learner who is doing well).
    # trap: built around one tempting mix-up. flawed: an invalid question with a hidden catch.
    # reuse: needs a value the learner stored earlier in the session (see MemoryBridge).
    # extra: a spare question like a core one, held back until the others have been seen.
    variant: Literal["core", "near", "transfer", "trap", "flawed", "reuse", "extra"] = "core"
    # Misconceptions a near or trap item is built around.
    targets: list[str] = Field(default_factory=list)
    trap_note: str = ""  # trap items: what the trap was, shown once the question is resolved
    flaw: Flaw | None = None  # flawed items only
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
    idea: str = ""  # explains the idea WITHOUT stating the answer; shown after a wrong try
    intuition: str = ""  # full explanation; shown once the question is resolved
    solution: str = ""
    thinking: Thinking | None = None
    # Chosen by the author as the one question of its lesson in the starting-point check.
    placement: bool = False
    check: list[str] = Field(default_factory=list)  # arithmetic facts, verified in tests

    @model_validator(mode="after")
    def _check_shape(self) -> Self:
        if self.placement and (
            self.role != "practice" or self.variant != "core" or self.difficulty != 2
        ):
            raise ValueError(f"item {self.id!r}: a placement item is a core practice item, level 2")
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
        if self.variant == "flawed":
            self._check_flawed()
        else:
            if self.flaw is not None:
                raise ValueError(f"item {self.id!r}: only flawed items carry a flaw")
            for label, text in (("idea", self.idea), ("intuition", self.intuition),
                                ("solution", self.solution)):  # fmt: skip
                if not text:
                    raise ValueError(f"item {self.id!r} needs its {label} text")
        if self.variant == "trap" and (not self.trap_note or not self.targets):
            raise ValueError(f"item {self.id!r}: a trap item needs targets and a trap note")
        texts = [("a hint", h) for h in self.hints] + [("the idea text", self.idea)]
        if self.thinking:
            texts += [("a thinking reply", a.response) for a in self.thinking.approaches]
            texts.append(("the best method text", self.thinking.best_method))
        for label, text in texts:
            if self.protected_values() & _numbers_in(text):
                raise ValueError(f"item {self.id!r}: {label} states the final answer")
        return self

    def _check_flawed(self) -> None:
        if self.flaw is None:
            raise ValueError(f"item {self.id!r}: a flawed item needs its flaw")
        if self.type != "numeric" or self.misconceptions or self.targets:
            raise ValueError(f"item {self.id!r}: a flawed item is numeric with no mix-up rules")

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


class TheoryBlock(_Strict):
    """One piece of teaching in the Explain step: a short text, a worked example, a shortcut..."""

    kind: Literal["text", "example", "shortcut", "warning"]
    title: str
    text: str = ""
    steps: list[str] = Field(default_factory=list)
    illustration: Illustration | None = None


class StageContent(_Strict):
    id: Literal["explore", "predict", "interact", "explain", "apply", "reflect"]
    title: str
    instruction: str
    detail: str = ""
    theory: list[TheoryBlock] = Field(default_factory=list)


InteractiveType = Literal[
    "square_grid",
    "root_tiles",
    "factor_tree",
    "pairing_board",
    "make_square",
    "root_estimator",
    "long_division",
    "story_decoder",
    "pattern_lab",
    "cube_lab",
    "exponent_lab",
    "powers_lab",
]


class Lesson(_Strict):
    """One micro-lesson following Explore, Predict, Interact, Explain, Apply, Reflect."""

    id: str
    title: str
    summary: str
    prerequisites: list[str] = Field(default_factory=list)
    objectives: list[str] = Field(min_length=2)
    interactive: InteractiveType
    interactive_config: dict[str, Any] = Field(default_factory=dict)
    estimated_minutes: int = Field(ge=3, le=30)
    stages: list[StageContent]
    predict_item: str
    apply_item: str
    check: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_stages(self) -> Self:
        if tuple(stage.id for stage in self.stages) != LOOP_STAGES:
            raise ValueError(
                f"lesson {self.id!r}: stages must follow Explore, Predict, Interact, Explain, "
                "Apply, Reflect"
            )
        explain = next(stage for stage in self.stages if stage.id == "explain")
        if len(explain.theory) < 3:
            raise ValueError(
                f"lesson {self.id!r}: the Explain step needs at least 3 teaching blocks"
            )
        return self


class PlannedLesson(_Strict):
    """A lesson that is not built yet. Questions that need it stay hidden until it exists."""

    id: str
    title: str
    summary: str


class ShowStep(_Strict):
    """A picture from the tutor's library to show at one step of a worked example."""

    kind: str
    params: dict[str, int]
    at: int = Field(default=0, ge=0)  # which step of that picture to draw


class WorkedStep(_Strict):
    text: str
    show: ShowStep | None = None


class WorkedExample(_Strict):
    """A fully worked solution to a question like the ones in a lesson, shown step by step when
    the learner asks to see a worked example. It is never the learner's own open question."""

    id: str
    group: str  # the lesson
    title: str
    question: str
    steps: list[WorkedStep] = Field(min_length=3)
    check: list[str] = Field(default_factory=list)  # arithmetic facts, verified in tests


class MemoryBridge(_Strict):
    """A value to remember from one question and reuse a few questions later (F09)."""

    id: str
    group: str  # the lesson
    store_item: str  # an ordinary practice question whose answer is remembered
    reuse_item: str  # a "reuse" question that needs that value
    label: str  # what the value is, for the reminder: "12²"
    reminder: str  # shown (at a small cost) if the learner cannot recall it


class PrerequisiteSkill(_Strict):
    """A skill a lesson takes for granted, checked at the start so the learner can warm up first."""

    id: str
    title: str
    plain_text: str  # one short sentence on what the skill is
    needed_by: list[str] = Field(min_length=1)  # ids of the lessons that need it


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
    lessons: list[Lesson] = Field(min_length=1)
    planned_lessons: list[PlannedLesson] = Field(default_factory=list)
    notes: list[Note] = Field(default_factory=list)
    bridges: list[MemoryBridge] = Field(default_factory=list)
    worked_examples: list[WorkedExample] = Field(default_factory=list)
    prerequisite_skills: list[PrerequisiteSkill] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_concept(self) -> Self:
        ids = [item.id for item in self.items]
        if len(set(ids)) != len(ids):
            raise ValueError("item ids must be unique")
        lesson_ids = [lesson.id for lesson in self.lessons]
        planned_ids = [lesson.id for lesson in self.planned_lessons]
        if len(set(lesson_ids + planned_ids)) != len(lesson_ids) + len(planned_ids):
            raise ValueError("lesson ids must be unique")
        by_id = {item.id: item for item in self.items}
        for lesson in self.lessons:
            for earlier in lesson.prerequisites:
                if earlier not in lesson_ids[: lesson_ids.index(lesson.id)]:
                    raise ValueError(
                        f"lesson {lesson.id!r}: prerequisite {earlier!r} must come earlier"
                    )
            for key, role in (
                (lesson.predict_item, "lesson_predict"),
                (lesson.apply_item, "lesson_apply"),
            ):
                item = by_id.get(key)
                if item is None or item.role != role or item.group != lesson.id:
                    raise ValueError(
                        f"lesson {lesson.id!r}: {key!r} must be a {role} item of this lesson"
                    )
            variants = {
                i.variant for i in self.items if i.role == "practice" and i.group == lesson.id
            }
            missing = {"core", "near", "transfer"} - variants
            if missing:
                raise ValueError(
                    f"lesson {lesson.id!r} needs practice questions of kinds {missing}"
                )
            if not any(i.role == "practice" and i.group == lesson.id for i in self.items):
                if lesson.id not in {"squares"}:
                    raise ValueError(f"lesson {lesson.id!r} has no practice questions")
        known = set(lesson_ids) | set(planned_ids)
        practice_per_lesson = {i.group for i in self.items if i.role == "practice"}
        self._check_prerequisites(lesson_ids)
        skill_ids = {s.id for s in self.prerequisite_skills}
        for item in self.items:
            if item.role == "prerequisite":
                if item.group not in skill_ids:
                    raise ValueError(f"item {item.id!r} belongs to unknown skill {item.group!r}")
                continue
            if item.group not in known:
                raise ValueError(f"item {item.id!r} belongs to unknown lesson {item.group!r}")
            if item.role != "practice" and item.group not in lesson_ids:
                raise ValueError(f"item {item.id!r}: lesson items must belong to a built lesson")
        if sum(1 for i in self.items if i.role == "practice") < 4:
            raise ValueError("need at least 4 practice items")
        del practice_per_lesson
        for note in self.notes:
            if set(note.lessons) - set(lesson_ids):
                raise ValueError(f"note {note.id!r} names an unknown lesson")
        self._check_bridges(by_id)
        example_ids = [e.id for e in self.worked_examples]
        if len(set(example_ids)) != len(example_ids):
            raise ValueError("worked example ids must be unique")
        for example in self.worked_examples:
            if example.group not in lesson_ids:
                raise ValueError(f"worked example {example.id!r}: unknown lesson")
        declared = {m.id for m in self.misconceptions}
        for item in self.items:
            if set(item.targets) - declared:
                raise ValueError(f"item {item.id!r} targets undeclared misconceptions")
            if item.targets and item.variant not in ("near", "trap"):
                raise ValueError(f"item {item.id!r}: only near and trap items name targets")
        for item in self.items:
            tags = [r.tag for r in item.misconceptions] + [
                o.misconception_tag for o in item.options if o.misconception_tag
            ]
            unknown = set(tags) - declared
            if unknown:
                raise ValueError(f"item {item.id!r} uses undeclared misconceptions {unknown}")
        return self

    def _check_prerequisites(self, lesson_ids: list[str]) -> None:
        skills = self.prerequisite_skills
        ids = [s.id for s in skills]
        if len(set(ids)) != len(ids):
            raise ValueError("prerequisite skill ids must be unique")
        if set(ids) & set(lesson_ids):
            raise ValueError("a skill id must not be the id of a lesson")
        for skill in skills:
            if set(skill.needed_by) - set(lesson_ids):
                raise ValueError(f"skill {skill.id!r} is needed by an unknown lesson")
            own = [i for i in self.items if i.role == "prerequisite" and i.group == skill.id]
            check = [i for i in own if i.variant == "core"]
            practice = [i for i in own if i.variant == "near"]
            if len(check) + len(practice) != len(own):
                raise ValueError(f"skill {skill.id!r}: questions are core (check) or near")
            if not 1 <= len(check) <= 2 or any(i.difficulty != 1 for i in check):
                raise ValueError(f"skill {skill.id!r}: needs 1 or 2 easy (level 1) check questions")
            if len(practice) < 4 or any(i.difficulty > 2 for i in practice):
                raise ValueError(
                    f"skill {skill.id!r}: needs at least 4 practice questions, level 1-2"
                )
        if not skills:
            if any(i.role == "prerequisite" or i.placement for i in self.items):
                raise ValueError("prerequisite or placement questions need prerequisite_skills")
            return
        placed = [i for i in self.items if i.placement]
        if len({i.group for i in placed}) != len(placed):
            raise ValueError("a lesson has at most one placement question")
        if any(i.group not in lesson_ids for i in placed):
            raise ValueError("a placement question must belong to a built lesson")
        if any(i.flaw or i.variant in ("trap", "flawed") or i.thinking for i in placed):
            raise ValueError("a placement question is plain: no trap, flaw or thinking prompt")

    def _check_bridges(self, by_id: dict[str, AssessmentItem]) -> None:
        ids = [b.id for b in self.bridges]
        if len(set(ids)) != len(ids):
            raise ValueError("bridge ids must be unique")
        reuse_used = [b.reuse_item for b in self.bridges]
        if len(set(reuse_used)) != len(reuse_used):
            raise ValueError("each reuse question belongs to one bridge")
        stores = [b.store_item for b in self.bridges]
        if len(set(stores)) != len(stores):
            raise ValueError("each stored question belongs to one bridge")
        for b in self.bridges:
            store, reuse = by_id.get(b.store_item), by_id.get(b.reuse_item)
            if store is None or reuse is None:
                raise ValueError(f"bridge {b.id!r}: unknown question")
            if (
                store.variant not in ("core", "near", "transfer", "extra")
                or store.type != "numeric"
            ):
                raise ValueError(f"bridge {b.id!r}: the stored question must be an ordinary "
                                 "numeric question")  # fmt: skip
            if reuse.variant != "reuse" or reuse.type != "numeric":
                raise ValueError(
                    f"bridge {b.id!r}: the reuse question must be a numeric reuse item"
                )
            if store.group != b.group or reuse.group != b.group:
                raise ValueError(
                    f"bridge {b.id!r}: both questions must belong to lesson {b.group!r}"
                )
            stored = store.protected_values()
            if not stored or stored & _numbers_in(b.reminder) != stored:
                raise ValueError(f"bridge {b.id!r}: the reminder must state the stored value")
            # The value must really have to be recalled: nothing the learner sees before the
            # reminder may state it.
            seen = [reuse.prompt, *reuse.hints, reuse.idea]
            if any(stored & _numbers_in(text) for text in seen):
                raise ValueError(f"bridge {b.id!r}: the reuse question gives the stored value away")
            # The reuse question must not name the store question's numbers either, or the
            # learner could simply work the earlier question out again.
            redo = _numbers_in(store.prompt)
            if any(redo & _numbers_in(text) for text in seen):
                raise ValueError(
                    f"bridge {b.id!r}: the reuse question lets the earlier sum be redone"
                )
            if reuse.answer == store.answer:
                raise ValueError(
                    f"bridge {b.id!r}: the reuse answer must differ from the stored one"
                )
        reuse_items = {i.id for i in self.items if i.variant == "reuse"}
        if reuse_items != set(reuse_used):
            raise ValueError("every reuse question must belong to a bridge")

    def item(self, item_id: str) -> AssessmentItem | None:
        return next((i for i in self.items if i.id == item_id), None)

    def lesson(self, lesson_id: str) -> Lesson | None:
        return next((lesson for lesson in self.lessons if lesson.id == lesson_id), None)


# How many easy prerequisite questions the starting-point check asks, per grade (Anish's choice).
CHECK_PREREQUISITES = {"7": 5, "8": 6}
# And how many placement questions (one per core lesson): 9 questions in all for Class 7, 12 for 8.
CHECK_PLACEMENT = {"7": 4, "8": 6}


class ContentPack(_Strict):
    """One curriculum slice: board, grade, subject, chapter and a concept."""

    curriculum: dict[str, str]
    grade: dict[str, str]
    subject: str
    chapter: str
    concept: Concept

    @model_validator(mode="after")
    def _check_starting_point(self) -> Self:
        concept = self.concept
        if not concept.prerequisite_skills:
            return self
        asked = sum(1 for i in concept.items if i.role == "prerequisite" and i.variant == "core")
        expected = CHECK_PREREQUISITES.get(self.grade.get("id", ""))
        if expected is not None and asked != expected:
            raise ValueError(f"the check needs {expected} easy prerequisite questions, not {asked}")
        placed = sum(1 for i in concept.items if i.placement)
        wanted = CHECK_PLACEMENT.get(self.grade.get("id", ""))
        if wanted is not None and placed != wanted:
            raise ValueError(f"the check needs {wanted} placement questions, not {placed}")
        return self
