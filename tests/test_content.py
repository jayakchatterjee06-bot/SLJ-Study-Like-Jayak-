import copy
import json
from typing import Any

import pytest
from pydantic import ValidationError

from app.features.curriculum.loader import SQUARE_NUMBERS_FILE, get_square_numbers
from app.features.curriculum.models import LOOP_STAGES, ContentPack


def raw() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(SQUARE_NUMBERS_FILE.read_text(encoding="utf-8"))
    return copy.deepcopy(data)


def test_sample_content_loads_and_has_the_full_learning_loop() -> None:
    concept = get_square_numbers().concept
    assert len(concept.lessons) >= 5
    for lesson in concept.lessons:
        assert tuple(s.id for s in lesson.stages) == LOOP_STAGES
    assert concept.author_status == "draft"  # not yet teacher-reviewed
    assert sum(1 for i in concept.items if i.role == "practice") >= 4


def test_every_item_has_staged_hints_and_hints_do_not_state_the_answer() -> None:
    for item in get_square_numbers().concept.items:
        assert len(item.hints) >= 2
        for hint in item.hints:
            assert not any(v in hint.split() for v in item.protected_values())


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda d: d["concept"].pop("mental_model"), "mental_model"),
        (lambda d: d["concept"].update(objectives=["only one"]), "objectives"),
        (lambda d: d["concept"].update(prerequisites=[]), "prerequisites"),
        (lambda d: d["concept"].update(misconceptions=[]), "misconceptions"),
        (
            lambda d: d["concept"]["lessons"][0].update(
                stages=d["concept"]["lessons"][0]["stages"][:-1]
            ),
            "stages must follow",
        ),
        (lambda d: d["concept"]["items"][2].update(hints=["only one hint"]), "hints"),
        (lambda d: d["concept"]["items"][2].pop("answer"), "needs an answer"),
        (lambda d: d["concept"]["items"][1].update(role="practice"), "must be a lesson_apply"),
        (
            lambda d: d["concept"]["items"][2]["misconceptions"][0].update(tag="unknown_tag"),
            "undeclared misconceptions",
        ),
        (
            lambda d: d["concept"]["items"][2].update(hints=["It is 49.", "Try 7 times 7"]),
            "final answer",
        ),
        (lambda d: d["concept"]["items"][3].update(correct_option="z"), "correct_option"),
    ],
)
def test_incomplete_or_inconsistent_content_is_rejected(mutate: Any, message: str) -> None:
    data = raw()
    mutate(data)
    with pytest.raises(ValidationError) as error:
        ContentPack.model_validate(data)
    assert message in str(error.value)


# ---- every arithmetic fact in the authored content is verified by code -----------------------
def _holds(expression: str) -> bool:
    """Evaluate a restricted arithmetic fact. Equalities are compared as numbers, so powers with
    negative exponents (which use floats in Python) do not trip over rounding."""
    import math

    plain = expression.replace("sum", "").replace("range", "").replace("and", "").replace("or", "")
    assert set(plain) <= set("0123456789+-*/%()=<>! .,"), expression
    for part in expression.split(" and "):
        if "==" in part:
            left, _, right = part.partition("==")
            a = eval(left, {"__builtins__": {}}, {"sum": sum, "range": range})  # noqa: S307
            b = eval(right, {"__builtins__": {}}, {"sum": sum, "range": range})  # noqa: S307
            if not math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12):
                return False
        elif not eval(part, {"__builtins__": {}}, {"sum": sum, "range": range}):  # noqa: S307
            return False
    return True


def test_every_authored_arithmetic_check_is_true() -> None:
    concept = get_square_numbers().concept
    expressions = [e for item in concept.items for e in item.check]
    expressions += [e for item in concept.items if item.flaw for e in item.flaw.check]
    expressions += [e for note in concept.notes for e in note.check]
    expressions += [e for lesson in concept.lessons for e in lesson.check]
    assert len(expressions) > 150
    wrong = [e for e in expressions if not _holds(e)]
    assert wrong == []


def test_numeric_answers_and_misconception_values_are_consistent() -> None:
    concept = get_square_numbers().concept
    for item in concept.items:
        if item.type != "numeric":
            continue
        for rule in item.misconceptions:
            assert item.answer not in rule.wrong_answers(), (item.id, rule.tag)


def test_every_item_explains_itself_and_hard_items_ask_how_the_learner_thinks() -> None:
    concept = get_square_numbers().concept
    for item in concept.items:
        if item.variant != "flawed":  # a flawed question explains itself through its flaw
            assert len(item.idea) > 40 and len(item.intuition) > 80, item.id
    thinking = [i for i in concept.items if i.thinking and i.variant != "flawed"]
    practice = [i for i in concept.items if i.role == "practice"]
    assert 3 <= len(thinking) <= 0.2 * len(practice)  # occasional, on hard questions only
    assert all(i.difficulty == 3 for i in thinking)
    for item in thinking:
        assert item.thinking is not None
        verdicts = {a.verdict for a in item.thinking.approaches}
        assert "sound" in verdicts and ("wrong" in verdicts or "partial" in verdicts)


def test_notes_cover_the_negative_number_questions_learners_ask() -> None:
    notes = {n.id: n for n in get_square_numbers().concept.notes}
    assert "(−1) × (−1) = 1" in notes["neg-times-neg"].text
    assert "(−5)² = (−5) × (−5) = 25" in notes["square-of-negative"].text


def test_every_lesson_teaches_before_it_asks() -> None:
    concept = get_square_numbers().concept
    built = {lesson.id for lesson in concept.lessons}
    planned = {p.id for p in concept.planned_lessons}
    for lesson in concept.lessons:
        explain = next(st for st in lesson.stages if st.id == "explain")
        kinds = {b.kind for b in explain.theory}
        assert len(explain.theory) >= 4, lesson.id
        assert "example" in kinds or lesson.id == "squares", lesson.id
        assert any(b.illustration for b in explain.theory), f"{lesson.id} needs a picture"
        assert any(b.kind == "shortcut" for b in explain.theory), f"{lesson.id} needs a shortcut"
    for item in concept.items:
        if item.role == "prerequisite":  # these belong to a skill, not to a lesson
            assert item.group in {s.id for s in concept.prerequisite_skills}
        else:
            assert item.group in built | planned
    # Questions from lessons that are not built yet are never offered.
    from app.features.practice.service import set_list

    offered = {s["id"] for s in set_list(concept)}
    assert offered == built and not offered & planned


def test_lesson_order_respects_prerequisites() -> None:
    seen: list[str] = []
    for lesson in get_square_numbers().concept.lessons:
        assert all(p in seen for p in lesson.prerequisites), lesson.id
        seen.append(lesson.id)


def test_story_decoder_stories_are_complete_and_their_arithmetic_is_checked() -> None:
    lesson = get_square_numbers().concept.lesson("story-sums")
    assert lesson is not None
    stories = lesson.interactive_config["stories"]
    assert len(stories) >= 4
    for story in stories:
        assert 0 <= story["asks_correct"] < len(story["asks"])
        assert 0 <= story["tool_correct"] < len(story["tools"])
        assert story["steps"] and story["check"]
        assert all(_holds(e) for e in story["check"])


def test_estimating_lesson_numbers_are_trapped_by_the_right_squares() -> None:
    import math

    lesson = get_square_numbers().concept.lesson("estimating-roots")
    assert lesson is not None
    for n in lesson.interactive_config["presets"]:
        a = math.isqrt(n)
        assert a * a <= n < (a + 1) ** 2
