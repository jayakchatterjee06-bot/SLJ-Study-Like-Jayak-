"""The starting-point check: which questions it asks, how the answers are read, where the learner
should start and which problems to give first. Deterministic rules only; no AI is involved.

A learner is never judged from one wrong answer: a skill with two questions needs both wrong to be
"not yet", and a skill with one question is never "not yet". "I don't know yet" counts exactly like
a wrong answer.
"""

from dataclasses import dataclass
from typing import Any

from app.features.curriculum.models import AssessmentItem, Concept, ContentPack, Lesson
from app.features.mastery.selection import _order
from app.features.practice.checker import check_answer
from app.features.practice.service import is_regular

READY, NEEDS_PRACTICE, NOT_YET = "ready", "needs_practice", "not_yet"
FAMILIAR, NEW = "familiar", "new"
PROBLEMS_NORMAL, PROBLEMS_SHORT = 8, 5  # 10 minutes get the short set
MAX_FROM_SKILLS = 3
SET_ID = "my-start"
STRETCH_LESSONS = 3  # "later lessons": the last few of the chapter


@dataclass(frozen=True)
class Answer:
    item_id: str
    response: str = ""
    dont_know: bool = False
    time_ms: int = 0


@dataclass(frozen=True)
class Plan:
    """What the chat learned. Only the goal, confidence and minutes change what is shown."""

    goal: str = "learn"
    confidence: str = "little"
    minutes: int = 20


class CheckError(ValueError):
    """The answers do not match the check's questions."""


# ---- the questions ---------------------------------------------------------------------------
def check_items(concept: Concept) -> list[AssessmentItem]:
    """Easy prerequisite questions first, in skill order, then one question per core lesson."""
    asked: list[AssessmentItem] = []
    for skill in concept.prerequisite_skills:
        asked += [
            i for i in concept.items
            if i.role == "prerequisite" and i.group == skill.id and i.variant == "core"
        ]  # fmt: skip
    placement = {i.group: i for i in concept.items if i.placement}
    asked += [placement[lesson.id] for lesson in concept.lessons if lesson.id in placement]
    return asked


def check_minutes(count: int) -> int:
    """About half a minute a question, rounded to a friendly number."""
    return max(1, round(count * 0.5))


# ---- reading the answers ---------------------------------------------------------------------
def grade(
    items: list[AssessmentItem], answers: list[Answer]
) -> dict[str, tuple[bool, tuple[str, ...]]]:
    """item id -> (correct, misconception tags). Every question must be answered exactly once."""
    wanted = {i.id: i for i in items}
    given = [a.item_id for a in answers]
    if len(set(given)) != len(given) or set(given) != set(wanted):
        raise CheckError("answer every question of the check exactly once")
    graded: dict[str, tuple[bool, tuple[str, ...]]] = {}
    for answer in answers:
        if answer.dont_know:
            graded[answer.item_id] = (False, ())
            continue
        result = check_answer(wanted[answer.item_id], answer.response)
        graded[answer.item_id] = (result.status == "correct", result.misconception_tags)
    return graded


def skill_status(asked: int, correct: int) -> str:
    if correct == asked:
        return READY
    if asked >= 2 and correct == 0:
        return NOT_YET
    return NEEDS_PRACTICE


# ---- where to start --------------------------------------------------------------------------
def _earliest_new_prerequisite(lesson: Lesson, concept: Concept, new: set[str]) -> Lesson:
    """Walk back through lesson prerequisites: start at the earliest one that is also new."""
    order = {les.id: n for n, les in enumerate(concept.lessons)}
    seen: set[str] = set()
    stack = [lesson.id]
    earliest = lesson
    while stack:
        current = concept.lesson(stack.pop())
        if current is None or current.id in seen:
            continue
        seen.add(current.id)
        if current.id in new and order[current.id] < order[earliest.id]:
            earliest = current
        stack.extend(current.prerequisites)
    return earliest


def _start_lesson(concept: Concept, statuses: dict[str, str]) -> tuple[Lesson, bool]:
    """(lesson, stretch). Stretch means every placement question was answered correctly."""
    new = {lid for lid, s in statuses.items() if s == NEW}
    if not new:
        return concept.lessons[-1], True
    first = next(les for les in concept.lessons if les.id in new)
    return _earliest_new_prerequisite(first, concept, new), False


# ---- the personal set of problems ------------------------------------------------------------
def _recency(seen: list[str]) -> dict[str, str]:
    """Rank by position: the later in the list, the more recently the question was met."""
    return {item_id: f"{n:06d}" for n, item_id in enumerate(seen)}


def _from_skills(concept: Concept, weak: list[str], seen: dict[str, str]) -> list[AssessmentItem]:
    pools = [
        _order([i for i in concept.items if i.role == "prerequisite" and i.group == skill
                and i.variant == "near"], seen)
        for skill in weak
    ]  # fmt: skip
    picked: list[AssessmentItem] = []
    depth = 0
    while len(picked) < MAX_FROM_SKILLS and any(depth < len(p) for p in pools):
        for pool in pools:
            if depth < len(pool) and len(picked) < MAX_FROM_SKILLS:
                picked.append(pool[depth])
        depth += 1
    return picked


def _lesson_pool(concept: Concept, lesson_id: str, max_level: int) -> list[AssessmentItem]:
    return [
        i for i in concept.items
        if is_regular(i) and i.group == lesson_id and not i.placement and i.difficulty <= max_level
    ]  # fmt: skip


def _from_lesson(
    concept: Concept, start: Lesson, count: int, taken: set[str], seen: dict[str, str]
) -> list[AssessmentItem]:
    """Easy-to-medium questions of the start lesson, ending with one transfer question if the
    lesson has one (at any level); later lessons fill in if the start lesson has too few."""
    transfer = _order(
        [
            i
            for i in _lesson_pool(concept, start.id, 3)
            if i.variant == "transfer" and i.id not in taken
        ],
        seen,
    )
    want_transfer = 1 if transfer and count >= 2 else 0
    room = count - want_transfer
    pool = _order([i for i in _lesson_pool(concept, start.id, 2) if i.id not in taken], seen)
    chosen = [i for i in pool if i.variant != "transfer"][:room]
    for lesson in concept.lessons[concept.lessons.index(start) + 1 :]:
        if len(chosen) >= room:
            break
        extra = _order(
            [
                i for i in _lesson_pool(concept, lesson.id, 2)
                if i.id not in taken and i not in chosen and i.variant != "transfer"
            ],
            seen,
        )  # fmt: skip
        chosen += extra[: room - len(chosen)]
    if want_transfer:
        chosen.append(transfer[0])
    return chosen


def _stretch(
    concept: Concept, count: int, taken: set[str], seen: dict[str, str]
) -> list[AssessmentItem]:
    """The hardest questions from the later lessons, taking turns between lessons: level 3 first,
    then level 2 if the later lessons do not have enough hard ones."""
    lessons = concept.lessons[-STRETCH_LESSONS:]
    chosen: list[AssessmentItem] = []
    for level in (3, 2):
        pools = [
            _order(
                [
                    i for i in _lesson_pool(concept, les.id, level)
                    if i.difficulty == level and i.id not in taken and i not in chosen
                ],
                seen,
            )
            for les in lessons
        ]  # fmt: skip
        depth = 0
        while len(chosen) < count and any(depth < len(p) for p in pools):
            for pool in pools:
                if depth < len(pool) and len(chosen) < count:
                    chosen.append(pool[depth])
            depth += 1
    return chosen


def my_problems(
    concept: Concept, weak: list[str], start: Lesson, stretch: bool, minutes: int, seen: list[str]
) -> list[str]:
    total = PROBLEMS_SHORT if minutes <= 10 else PROBLEMS_NORMAL
    recency = _recency(seen)
    problems = _from_skills(concept, weak, recency)
    taken = {i.id for i in problems}
    room = total - len(problems)
    rest = (
        _stretch(concept, room, taken, recency)
        if stretch
        else _from_lesson(concept, start, room, taken, recency)
    )
    ids = [i.id for i in [*problems, *rest]]
    return list(dict.fromkeys(ids))  # no repeats, order kept


# ---- the result ------------------------------------------------------------------------------
def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _message(
    plan: Plan, warm_up: list[str], start: Lesson, stretch: bool, new_count: int, asked: int
) -> str:
    if warm_up:
        return f"A quick warm-up on {_join(warm_up)} first, then we start with {start.title}."
    if stretch:
        return "You already know a lot. Let's stretch you with harder questions."
    if plan.confidence == "very" and asked and new_count * 2 >= asked:
        return f"Let's make sure the basics are solid first, starting with {start.title}."
    return f"A good place to start is {start.title}. It is new for you, and the next ideas build on it."


def build_result(
    pack: ContentPack,
    chapter_id: str,
    answers: list[Answer],
    plan: Plan,
    seen: list[str],
    created_at: str,
) -> tuple[dict[str, Any], dict[str, tuple[bool, tuple[str, ...]]]]:
    """(the result to show and save, each question's grading for the learner's own record)."""
    concept = pack.concept
    items = check_items(concept)
    graded = grade(items, answers)
    skills = []
    for skill in concept.prerequisite_skills:
        own = [i for i in items if i.role == "prerequisite" and i.group == skill.id]
        right = sum(1 for i in own if graded[i.id][0])
        skills.append({"id": skill.id, "title": skill.title, "status": skill_status(len(own), right),
                       "correct": right, "asked": len(own)})  # fmt: skip
    lesson_titles = {les.id: les.title for les in concept.lessons}
    lessons = [
        {"id": i.group, "title": lesson_titles[i.group], "status": FAMILIAR if graded[i.id][0] else NEW}
        for i in items if i.placement
    ]  # fmt: skip
    statuses = {lesson["id"]: lesson["status"] for lesson in lessons}
    start, stretch = _start_lesson(concept, statuses)
    not_yet = [s for s in skills if s["status"] == NOT_YET]
    needs = [s for s in skills if s["status"] == NEEDS_PRACTICE]
    weak = [str(s["id"]) for s in [*not_yet, *needs]]
    warm_up = [str(s["title"]).lower() for s in not_yet]
    new_count = sum(1 for s in statuses.values() if s == NEW)
    message = _message(plan, warm_up, start, stretch, new_count, len(statuses))
    if stretch:
        reason = f"You already know a lot, so {start.title} comes with harder questions."
    elif warm_up:
        reason = f"After the warm-up, {start.title} is the first lesson that is new for you."
    else:
        reason = f"{start.title} is the first lesson that is new for you."
    problems = my_problems(concept, weak, start, stretch, plan.minutes, seen)
    result: dict[str, Any] = {
        "chapter": chapter_id,
        "grade": pack.grade.get("id", ""),
        "created_at": created_at,
        "skills": skills,
        "lessons": lessons,
        "start": {"lesson_id": start.id, "title": start.title, "reason": reason,
                  "href": f"/lesson/{start.id}"},
        "revise_first": [{"skill_id": s["id"], "title": s["title"]} for s in [*not_yet, *needs]],
        "problem_ids": problems,
        "primary": "lesson" if plan.goal in ("learn", "doubt") else "problems",
        "message": message,
    }  # fmt: skip
    return result, graded


def report_line(concept: Concept, start_lesson: str, skills: dict[str, str]) -> str | None:
    """One line for the progress report, built only from ids the content knows."""
    lesson = concept.lesson(start_lesson)
    if lesson is None:
        return None
    titles = {s.id: s.title.lower() for s in concept.prerequisite_skills}
    ready = [titles[k] for k, v in skills.items() if k in titles and v == READY]
    line = f"Started from {lesson.title} after a quick check"
    if ready:
        line += f"; {_join(ready)} {'was' if len(ready) == 1 else 'were'} ready"
    return line + "."
