"""The starting-point check's content: prerequisite skills, their questions and the placement
marks, for both grades. (The arithmetic facts on every item are verified here too.)"""

import json
import re
from typing import Any

import pytest
from pydantic import ValidationError

from app.features.curriculum.loader import CONTENT_DIR, get_pack
from app.features.curriculum.models import ContentPack
from app.features.identity.chat import CHECK_SIZE
from app.features.practice.service import is_regular
from tests.test_content import _holds

GRADES = ["7", "8"]
FILES = {
    "7": CONTENT_DIR / "cbse/class7/squares-cubes-exponents.json",
    "8": CONTENT_DIR / "cbse/class8/square-numbers.json",
}


def pack(grade: str) -> ContentPack:
    found = get_pack("squares-cubes-exponents", grade)
    assert found is not None
    return found


def raw(grade: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(FILES[grade].read_text())
    return data


@pytest.mark.parametrize("grade", GRADES)
def test_the_check_has_the_agreed_number_of_easy_and_placement_questions(grade: str) -> None:
    concept = pack(grade).concept
    easy = [i for i in concept.items if i.role == "prerequisite" and i.variant == "core"]
    placed = [i for i in concept.items if i.placement]
    assert len(easy) == {"7": 5, "8": 6}[grade]
    assert all(i.difficulty == 1 for i in easy)
    assert len(placed) == {"7": 4, "8": 6}[grade]
    assert all(i.difficulty == 2 and i.role == "practice" for i in placed)
    assert len(easy) + len(placed) == CHECK_SIZE[grade][0]  # 9 and 12, as the chat promises


@pytest.mark.parametrize("grade", GRADES)
def test_every_skill_has_one_or_two_check_questions_and_four_practice_questions(
    grade: str,
) -> None:
    concept = pack(grade).concept
    by_skill = {s.id: s for s in concept.prerequisite_skills}
    assert set(by_skill) >= {"mult-facts", "area-tiles", "repeated-mult"}
    assert ("factors" in by_skill) == (grade == "8")  # factors is a Class 8 skill only
    lessons = {lesson.id for lesson in concept.lessons}
    for skill in by_skill.values():
        own = [i for i in concept.items if i.role == "prerequisite" and i.group == skill.id]
        assert 1 <= sum(1 for i in own if i.variant == "core") <= 2, skill.id
        assert sum(1 for i in own if i.variant == "near") == 4, skill.id
        assert set(skill.needed_by) <= lessons, skill.id
    assert sum(1 for i in concept.items if i.role == "prerequisite") == {"7": 17, "8": 22}[grade]


@pytest.mark.parametrize("grade", GRADES)
def test_every_new_item_is_complete_and_its_arithmetic_is_true(grade: str) -> None:
    concept = pack(grade).concept
    new = [i for i in concept.items if i.role == "prerequisite"]
    for item in new:
        assert len(item.hints) >= 2 and len(item.idea) > 40 and len(item.intuition) > 80, item.id
        assert item.check and all(_holds(e) for e in item.check), item.id
        for rule in item.misconceptions:
            assert item.answer not in rule.wrong_answers(), (item.id, rule.tag)
    # the practice questions teach: a numeric one names its likely wrong answers
    assert any(i.misconceptions for i in new if i.type == "numeric")
    if grade == "8":  # the factors questions are multiple choice, with a tag on each wrong option
        assert any(o.misconception_tag for i in new for o in i.options)


@pytest.mark.parametrize("grade", GRADES)
def test_regular_practice_never_includes_prerequisite_items(grade: str) -> None:
    concept = pack(grade).concept
    assert not any(is_regular(i) for i in concept.items if i.role == "prerequisite")


def test_class_7_wording_stays_plain() -> None:
    text = json.dumps([i for i in raw("7")["concept"]["items"] if i["role"] == "prerequisite"])
    text += json.dumps(raw("7")["concept"]["prerequisite_skills"])
    for banned in ("perfect square", "factor", "units digit", "divisib"):
        assert banned not in text.lower(), banned


@pytest.mark.parametrize("grade", GRADES)
def test_placement_items_are_plain_questions_one_per_lesson(grade: str) -> None:
    concept = pack(grade).concept
    placed = [i for i in concept.items if i.placement]
    assert len({i.group for i in placed}) == len(placed)
    assert all(i.variant == "core" and i.thinking is None and i.flaw is None for i in placed)
    assert all(not i.prompt.lower().startswith("spot") for i in placed)


# ---- the validator refuses a badly built check ----------------------------------------------
def _broken(grade: str, change: Any) -> None:
    data = raw(grade)
    change(data["concept"])
    ContentPack.model_validate(data)


def test_validator_refuses_a_skill_with_three_check_questions() -> None:
    def three(concept: dict[str, Any]) -> None:
        extra = next(i for i in concept["items"] if i["id"] == "pre7-mult-p1")
        concept["items"].append({**extra, "id": "pre7-mult-x", "variant": "core", "difficulty": 1})

    with pytest.raises(ValidationError, match="1 or 2 easy"):
        _broken("7", three)


def test_validator_refuses_a_hard_check_question() -> None:
    def harder(concept: dict[str, Any]) -> None:
        next(i for i in concept["items"] if i["id"] == "pre7-mult-c1")["difficulty"] = 2

    with pytest.raises(ValidationError, match="easy"):
        _broken("7", harder)


def test_validator_refuses_too_few_practice_questions() -> None:
    def fewer(concept: dict[str, Any]) -> None:
        concept["items"] = [i for i in concept["items"] if i["id"] != "pre7-area-p4"]

    with pytest.raises(ValidationError, match="at least 4 practice"):
        _broken("7", fewer)


def test_validator_refuses_a_skill_needed_by_an_unknown_lesson() -> None:
    def unknown(concept: dict[str, Any]) -> None:
        concept["prerequisite_skills"][0]["needed_by"] = ["no-such-lesson"]

    with pytest.raises(ValidationError, match="unknown lesson"):
        _broken("7", unknown)


def test_validator_refuses_the_wrong_number_of_check_questions_for_the_grade() -> None:
    def fewer(concept: dict[str, Any]) -> None:
        concept["items"] = [i for i in concept["items"] if i["id"] != "pre8-mult-c2"]

    with pytest.raises(ValidationError, match="needs 6 easy prerequisite"):
        _broken("8", fewer)  # 5 easy questions in a Class 8 check


def test_validator_refuses_a_placement_mark_on_a_trap_or_a_second_per_lesson() -> None:
    def second(concept: dict[str, Any]) -> None:
        other = next(i for i in concept["items"]
                     if i["group"] == "square-roots" and i["role"] == "practice"
                     and i.get("variant", "core") == "core" and i["difficulty"] == 2
                     and not i.get("placement"))  # fmt: skip
        other["placement"] = True

    with pytest.raises(ValidationError, match="at most one placement"):
        _broken("7", second)

    def on_a_near_item(concept: dict[str, Any]) -> None:
        next(i for i in concept["items"] if i["id"] == "pre7-mult-p1")["placement"] = True

    with pytest.raises(ValidationError, match="placement item is a core practice"):
        _broken("7", on_a_near_item)


def test_ids_in_the_check_are_unique_across_both_grades_files() -> None:
    for grade in GRADES:
        ids = [i.id for i in pack(grade).concept.items]
        assert len(ids) == len(set(ids))
        assert all(re.fullmatch(r"[a-z0-9-]+", i) for i in ids)
