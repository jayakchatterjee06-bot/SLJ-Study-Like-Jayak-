"""Every chapter level that is ready: it loads, its arithmetic holds, and the app serves it."""

import pytest
from fastapi.testclient import TestClient

from app.features.curriculum.catalog import get_catalog
from app.features.curriculum.loader import get_pack
from app.features.curriculum.models import ContentPack
from app.features.curriculum.selection import parse_choice
from app.features.mastery.engine import lesson_mastery
from app.features.mastery.selection import plan_practice
from app.main import app
from tests.test_content import _holds

client = TestClient(app)
READY = [(c.id, g) for c in get_catalog().chapters for g, s in c.levels.items() if s == "ready"]


def pack(chapter: str, grade: str) -> ContentPack:
    found = get_pack(chapter, grade)
    assert found is not None
    return found


def test_the_two_levels_of_the_first_chapter_are_both_ready() -> None:
    assert READY == [("squares-cubes-exponents", "7"), ("squares-cubes-exponents", "8")]


@pytest.mark.parametrize(("chapter", "grade"), READY)
def test_a_ready_level_says_which_grade_it_is_for(chapter: str, grade: str) -> None:
    assert pack(chapter, grade).grade["id"] == grade


@pytest.mark.parametrize(("chapter", "grade"), READY)
def test_every_arithmetic_fact_in_a_level_is_true(chapter: str, grade: str) -> None:
    concept = pack(chapter, grade).concept
    facts = [e for i in concept.items for e in i.check]
    facts += [e for i in concept.items if i.flaw for e in i.flaw.check]
    facts += [e for n in concept.notes for e in n.check]
    facts += [e for lesson in concept.lessons for e in lesson.check]
    assert facts and [e for e in facts if not _holds(e)] == []


@pytest.mark.parametrize(("chapter", "grade"), READY)
def test_every_lesson_of_a_level_can_plan_practice_for_every_state(
    chapter: str, grade: str
) -> None:
    concept = pack(chapter, grade).concept
    by_id = {i.id: i for i in concept.items}
    for lesson in concept.lessons:
        for started in (False, True):
            state = lesson_mastery(lesson.id, [], by_id, started)
            plan = plan_practice(concept.items, state, [], lesson.id, concept.bridges)
            assert len(plan.item_ids) >= 4
            assert len(plan.item_ids) == len(set(plan.item_ids))


def test_grade_7_is_a_lighter_level_than_grade_8() -> None:
    low, high = (
        pack("squares-cubes-exponents", "7").concept,
        pack("squares-cubes-exponents", "8").concept,
    )
    assert [lesson.id for lesson in low.lessons] == [
        "squares",
        "square-roots",
        "cubes",
        "exponents",
    ]
    assert len(low.lessons) < len(high.lessons)
    easy = [i.difficulty for i in low.items if i.variant == "core"]
    hard = [i.difficulty for i in high.items if i.variant == "core"]
    assert sum(easy) / len(easy) < sum(hard) / len(hard)


def test_grade_7_exponents_do_not_use_negative_powers() -> None:
    concept = pack("squares-cubes-exponents", "7").concept
    text = " ".join(i.prompt for i in concept.items if i.group == "exponents")
    assert "⁻" not in text and "negative exponent" not in text.lower()
    lesson = concept.lesson("exponents")
    assert lesson and lesson.interactive == "powers_lab"


def test_each_level_keeps_its_own_lesson_ids_apart() -> None:
    assert {lesson["id"] for lesson in lessons("7")} == {
        "squares",
        "square-roots",
        "cubes",
        "exponents",
    }
    assert len(lessons("8")) == 11
    assert len(lessons(None)) == 11  # no choice yet: the first chapter at Grade 8


def lessons(grade: str | None) -> list[dict[str, object]]:
    cookies = {"Cookie": f"slj_choice=squares-cubes-exponents:{grade}"} if grade else {}
    body = client.get("/api/lessons", headers=cookies).json()
    result: list[dict[str, object]] = body["lessons"]
    return result


def test_a_choice_that_is_not_ready_or_not_valid_falls_back() -> None:
    assert parse_choice("integers:7") is None
    assert parse_choice("squares-cubes-exponents:6") is None
    assert parse_choice("nonsense") is None
    assert parse_choice("squares-cubes-exponents:7") == ("squares-cubes-exponents", "7")
    assert len(lessons("6")) == 11


def test_practice_and_tutor_follow_the_level_picked() -> None:
    cookies = {"Cookie": "slj_choice=squares-cubes-exponents:7"}
    sets = client.get("/api/practice/sets", headers=cookies).json()["sets"]
    assert [s["id"] for s in sets] == ["squares", "square-roots", "cubes", "exponents"]
    plan = client.post("/api/practice/plan", json={"group": "exponents"}, headers=cookies).json()
    assert plan["items"] and all(i["group"] == "exponents" for i in plan["items"])
    asked = client.post(
        "/api/tutor",
        headers=cookies,
        json={"message": "what is an exponent", "screen": "practice", "item_id": "ex7-q1"},
    ).json()
    assert asked["scope"] == "in_scope" and "base" in asked["reply"].lower()
    # Grade 8 has no item with that id.
    assert (
        client.post("/api/practice/check", json={"item_id": "ex7-q1", "response": "81"}).status_code
        == 404
    )
    right = client.post(
        "/api/practice/check", headers=cookies, json={"item_id": "ex7-q1", "response": "81"}
    ).json()
    assert right["status"] == "correct"


def test_the_pages_say_which_level_they_teach() -> None:
    page = client.get("/learn", headers={"Cookie": "slj_choice=squares-cubes-exponents:7"}).text
    assert "Class 7" in page
    assert "Class 8" in client.get("/learn").text
