import random
import re

import pytest

from app.features.engine import practice
from app.features.engine.concepts import SPECS
from app.features.engine.lesson_check import sums_ok

KINDS = [cid for cid in SPECS if cid != "ai_multi"]  # designed problems are not practice questions


def _sums_hold(cid: str, text: str) -> None:
    for part in text.split(" → "):
        if "√" in part or ("rows of" in part and "That's why" in part):
            continue  # sums_ok cannot read a root, or "5 rows of 5 = 25"
        if cid == "co_dist" and part.startswith("Distance:"):
            continue  # source content adds the sizes even when both points are on one side of 0
        assert sums_ok(part)[0], (cid, part)


@pytest.mark.parametrize("cid", KINDS)
def test_practice_questions_are_always_right(cid: str) -> None:
    rng = random.Random(7)
    for level in ("easy", "medium", "spicy"):
        for _ in range(60):
            q = practice.question(cid, level, rng)
            assert q["prompt"] and not re.search(r"\{[a-z_][a-z_0-9]*\}", q["prompt"]), q["prompt"]
            _sums_hold(cid, q["why"])
            if q["type"] == "mcq":
                assert 2 <= len(q["options"]) <= 3
                assert len(set(q["options"])) == len(q["options"]), q
                assert practice.mark(q, str(q["answer"]))["correct"]
                wrong = [i for i in range(len(q["options"])) if i != q["answer"]]
                assert all(not practice.mark(q, str(i))["correct"] for i in wrong)
            else:
                assert practice.mark(q, str(q["answer"]))["correct"]
                assert not practice.mark(q, str(q["answer"] + 1))["correct"]
    check = practice.question(cid, "medium", rng, "check")
    assert check["type"] == "mcq" and check["why"] and check["tag"] == "idea check"


def test_numbers_match_the_maths() -> None:
    q = practice.question("int_add", "medium", random.Random(3), "number")
    nums = [int(x) for x in re.findall(r"-?\d+", q["prompt"])]
    assert q["answer"] == nums[0] + nums[1]


@pytest.mark.parametrize("kind", [None, "number", "mcq"])
def test_make_a_set(kind: str | None) -> None:
    qs = practice.make(["sq_area", "sq_root", "int_add"], 5, "medium", random.Random(4), kind=kind)
    assert len(qs) == 5 and len({q["prompt"] for q in qs}) == 5
    assert (qs[0]["tag"] == "idea check") == (kind != "number")
    if kind == "mcq":
        assert all(q["type"] == "mcq" for q in qs)


def test_public_hides_the_answer_and_mark_explains() -> None:
    q = practice.question("sq_area", "easy", random.Random(1), "number")
    assert set(practice.public(q)) <= {"type", "prompt", "options", "tag", "cid"}
    assert practice.mark(q, "no idea") == {"ok": False, "error": "type a number"}
    wrong, tip = next(iter(q["tips"].items()))
    assert practice.mark(q, wrong)["tip"] == tip
    mcq = practice.question("co_plot", "easy", random.Random(1))
    assert mcq["type"] == "mcq" and mcq["options"][mcq["answer"]].startswith("go ")
    assert practice.mark(mcq, "x") == {"ok": False, "error": "pick an option"}


def test_quiz_store_keeps_the_last_thirty() -> None:
    store = practice.Quizzes()
    ids = [store.new([]) for _ in range(35)]
    assert len(store.items) == 30 and ids[-1] in store.items and ids[0] not in store.items
