"""Worked examples and harder questions, asked for in the tutor."""

import re

import pytest
from fastapi.testclient import TestClient

from app.features.curriculum.loader import get_pack, get_square_numbers
from app.features.tutor import actions, visuals
from app.main import app
from tests.test_content import _holds

client = TestClient(app)
G8 = get_square_numbers().concept
PACKS = {"8": G8, "7": (get_pack("squares-cubes-exponents", "7") or get_pack("x", "y")).concept}  # type: ignore[union-attr]
SEVEN = {"Cookie": "slj_choice=squares-cubes-exponents:7"}


def ask(message: str, **extra: object) -> dict[str, object]:
    body = {"message": message, "screen": "practice", "item_id": "sq-p3", **extra}
    reply: dict[str, object] = client.post("/api/tutor", json=body).json()
    return reply


# ---- what counts as asking ---------------------------------------------------------------------
@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("show me a worked example", "example"),
        ("can you show me an example", "example"),
        ("walk me through one", "example"),
        ("show me how to solve this kind of question step by step", "example"),
        ("give me a harder question", "harder"),
        ("this is too easy, something harder please", "harder"),
        ("I want a more difficult one", "harder"),
        ("challenge me", "harder"),
        ("why is 12² not 24", None),
        ("give me a hint", None),
        ("what is a cube", None),
    ],
)
def test_the_two_requests_are_recognised(message: str, expected: str | None) -> None:
    assert actions.detect(message) == expected


def test_a_long_message_is_not_treated_as_a_request() -> None:
    assert actions.detect("I was thinking about my homework " * 6 + "show me an example") is None


# ---- worked examples ------------------------------------------------------------------------
@pytest.mark.parametrize("grade", ["7", "8"])
def test_every_lesson_has_two_worked_examples_that_are_true_and_drawable(grade: str) -> None:
    concept = PACKS[grade]
    for lesson in concept.lessons:
        mine = [e for e in concept.worked_examples if e.group == lesson.id]
        assert len(mine) >= 2, (grade, lesson.id)
    for example in concept.worked_examples:
        assert example.check and all(_holds(fact) for fact in example.check), example.id
        for step in example.steps:
            if step.show:
                built = visuals.build(step.show.kind, step.show.params)
                assert built is not None and step.show.at < len(built.steps), example.id


def test_a_worked_example_comes_back_step_by_step_with_its_pictures() -> None:
    body = ask("show me a worked example", lesson_id="squares", item_state="solved")
    example = body["example"]
    assert isinstance(example, dict) and example["question"] and len(example["steps"]) >= 3
    assert body["scope"] == "in_scope" and body["challenge"] is None and body["visual"] is None
    assert any(step["show"] for step in example["steps"])


def test_the_next_request_shows_a_different_example() -> None:
    first = ask("show me a worked example", lesson_id="squares", item_state="solved")["example"]
    assert isinstance(first, dict)
    second = ask(
        "show me another example",
        lesson_id="squares",
        item_state="solved",
        seen_example_ids=[first["id"]],
    )["example"]
    assert isinstance(second, dict) and second["id"] != first["id"]


def test_an_open_question_never_gets_its_answer_in_an_example() -> None:
    # sq-p3 asks 12² = 144. No example for squares may mention 144 while it is open.
    body = ask("show me a worked example", lesson_id="squares", item_state="open")
    example = body["example"]
    if example is not None:
        assert isinstance(example, dict)
        text = example["question"] + " ".join(s["text"] for s in example["steps"])
        assert "144" not in re.findall(r"\d+", text)
    else:
        assert "once you have solved" in str(body["reply"])


def test_an_example_for_the_level_picked() -> None:
    body = client.post(
        "/api/tutor",
        json={"message": "show me a worked example", "screen": "lesson", "lesson_id": "exponents"},
        headers=SEVEN,
    ).json()
    assert body["example"]["title"].startswith(("Multiplying powers", "A power of a power"))
    assert "negative" not in str(body["example"]).lower()


def test_an_example_request_off_topic_is_still_refused() -> None:
    body = ask("show me an example of a good poem")
    assert body["scope"] == "refused" and body["example"] is None


# ---- harder questions -----------------------------------------------------------------------
def test_a_harder_question_comes_back_as_a_new_checkable_question() -> None:
    body = ask("give me a harder question", item_id="sq-p1", lesson_id="squares")
    item = body["challenge"]
    assert isinstance(item, dict) and item["group"] == "squares" and item["difficulty"] > 1
    assert item["id"] != "sq-p1" and "answer" not in str(item)
    assert "current question stays" in str(body["reply"])
    check = client.post("/api/practice/check", json={"item_id": item["id"], "response": "0"}).json()
    assert check["status"] in (
        "incorrect",
        "correct",
        "invalid",
    )  # graded by the checker, as any question


def test_it_is_harder_than_the_current_question_and_never_one_already_met() -> None:
    by_id = {i.id: i for i in G8.items}
    seen: list[str] = []
    levels: list[int] = []
    for _ in range(6):
        body = ask(
            "give me a harder question", item_id="sq-p1", lesson_id="squares", seen_item_ids=seen
        )
        challenge = body["challenge"]
        if challenge is None:
            break
        item: dict[str, str] = dict(challenge)  # type: ignore[call-overload]
        assert item["id"] not in seen and by_id[item["id"]].variant in ("core", "extra", "transfer")
        levels.append(by_id[item["id"]].difficulty)
        seen.append(item["id"])
    assert levels and min(levels) >= 2
    assert levels == sorted(levels)  # the next step up first


def test_when_the_hard_ones_are_used_up_it_says_so_kindly() -> None:
    hard = [i.id for i in G8.items if i.group == "squares" and i.role == "practice"]
    body = ask(
        "give me a harder question", item_id="sq-p1", lesson_id="squares", seen_item_ids=hard
    )
    assert body["challenge"] is None and "hardest questions" in str(body["reply"])


def test_the_harder_question_follows_the_level_picked() -> None:
    body = client.post(
        "/api/tutor",
        json={
            "message": "give me a harder question",
            "screen": "practice",
            "item_id": "ex7-q1",
            "lesson_id": "exponents",
        },
        headers=SEVEN,
    ).json()
    challenge: dict[str, str] = body["challenge"]
    assert challenge["group"] == "exponents" and challenge["id"].startswith("ex7-")
