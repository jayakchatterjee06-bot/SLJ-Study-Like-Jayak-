import random
import re
from typing import Any

import pytest

from app.features.engine import content
from app.features.engine.concepts import (
    BASICS,
    CHALLENGES,
    DIAGNOSE,
    MULTI_GRADE,
    SHAPE_TOPIC,
    SHAPES,
    SPECS,
    all_facts,
    answer_strings,
    check,
    fit,
    from_numbers,
    show,
)
from app.features.engine.generator import fill

SENTINELS = (-999, (-999, -999))


def _round_trip_numbers(cid: str, p: dict[str, Any]) -> list[int] | None:
    """The numbers `fit` needs to rebuild this problem, or None where the source can't rebuild it."""
    if cid in ("co_read", "ai_multi"):  # no numbers in the story
        return None
    if cid == "co_translate":  # the story shows sizes; the direction travels as a sign
        return [p["x0"], p["y0"], p["sx"] * p["dx"], p["sy"] * p["dy"]]
    if cid == "sq_grow_to" and p["N"] <= 16:  # as in the source: a small N is read as the side
        return None
    return SPECS[cid].story_numbers(p)


@pytest.mark.parametrize("cid", list(SPECS))
def test_every_kind_picks_answers_and_marks(cid: str) -> None:
    spec = SPECS[cid]
    for spice in (1, 2, 3):
        for seed in range(40):
            p = spec.pick(spice, random.Random(seed))
            assert p == spec.pick(spice, random.Random(seed))
            ans = spec.answer(p)
            assert ans == spec.answer(dict(p))
            assert check(cid, p, ans) == {"result": "correct", "answer": ans}
            for mid, wrong in spec.wrong(p).items():
                if wrong in SENTINELS:
                    continue
                r = check(cid, p, wrong)
                if cid == "co_mid" and mid == "not_halved" and wrong == ans:  # source: sums of 0
                    continue
                assert wrong != ans, (cid, mid, p)
                assert r["result"] in ("misconception", "wrong"), (cid, mid, p)
                if r["result"] == "misconception":
                    assert spec.wrong(p)[r["id"]] == wrong
            assert isinstance(spec.story_numbers(p), list)
            facts = all_facts(cid, p)
            assert facts["answer"] == show(ans)
            assert all(isinstance(v, str) for v in facts.values())
            assert answer_strings(cid, p)[0] == show(ans)
            numbers = _round_trip_numbers(cid, p)
            if numbers is not None:
                back = fit(cid, numbers, {"axis": p.get("axis"), "dir": p.get("dir")})
                assert back is not None and spec.answer(back) == ans, (cid, p, back)


@pytest.mark.parametrize("cid", list(SPECS))
def test_every_kind_has_content_for_its_mistakes(cid: str) -> None:
    p = SPECS[cid].pick(2, random.Random(1))
    assert set(SPECS[cid].wrong(p)) <= set(content.concept(cid)["misconceptions"]), cid


def test_wrong_numbers_say_which_way() -> None:
    p = {"n": 5}
    assert check("sq_area", p, 99)["direction"] == "high"
    assert check("sq_area", p, 1)["direction"] == "low"


def test_every_shape_has_full_content_and_filled_lines() -> None:
    rng = random.Random(11)
    for cid, topic in SHAPE_TOPIC.items():
        spec, doc = SPECS[cid], content.concept(cid)
        assert doc["parent"] in SHAPES and cid in SHAPES[doc["parent"]] and topic in SHAPES
        assert (
            doc["explain"]["check"]["q"] != content.concept(doc["parent"])["explain"]["check"]["q"]
        )
        for spice in (1, 2, 3):
            for _ in range(25):
                p = spec.pick(spice, rng)
                f = {**all_facts(cid, p), "unit": "tiles", "unit_one": "tile"}
                lines = doc["hints"] + doc["steps"]
                lines += list(doc["misconceptions"].values()) + list(doc["think"].values())
                for line in lines:
                    assert "{" not in fill(line, f), (cid, line)


def test_hints_before_the_last_never_state_the_answer() -> None:
    rng = random.Random(7)
    for cid, spec in SPECS.items():
        if spec.kind != "number" or cid == "ai_multi":
            continue
        for _ in range(30):
            p = spec.pick(2, rng)
            f = {**all_facts(cid, p), "item": "x", "obj": "x"}
            ans = f["answer"]
            given = {str(v) for v in p.values()}
            given |= {str(abs(v)) for v in p.values() if isinstance(v, (int, float))}
            for hint in content.concept(cid)["hints"][:-1]:
                nums = re.findall(r"-?\d+", fill(hint, f))
                assert ans not in nums or ans in given, (cid, hint, p)


def test_new_kinds_mark_the_classic_mistakes() -> None:
    p = {"r": 7, "g": 4}
    assert SPECS["int_tokens"].answer(p) == -3 and SPECS["int_tokens"].wrong(p)["counted_all"] == 11
    assert SPECS["int_subneg"].answer({"a": 5, "b": 3}) == 8
    assert SPECS["int_subneg"].wrong({"a": 5, "b": 3})["took_away"] == 2
    assert SPECS["int_negneg"].answer({"a": 4, "b": 6}) == 24
    assert SPECS["sq_gap"].answer({"n": 7, "n2": 49, "n12": 64}) == 14
    assert SPECS["sq_border"].answer({"n": 5}) == 24
    assert SPECS["sq_border"].wrong({"n": 5})["no_corners"] == 20
    back = fit("co_axis", [5], {"axis": "x", "dir": "left"})
    assert back is not None and back["x"] == -5
    assert SPECS["co_axisdist"].answer({"x": -3, "y": 5, "axis": "x"}) == 5
    assert SPECS["co_end"].answer({"x1": 1, "y1": -1, "mx": 3, "my": 2, "x": 5, "y": 5}) == (5, 5)
    rng = random.Random(5)
    for _ in range(50):
        q = SPECS["co_diag"].pick(3, rng)
        assert SPECS["co_diag"].answer(q) ** 2 == q["dx"] ** 2 + q["dy"] ** 2
        assert max(map(abs, (q["x1"], q["y1"], q["x2"], q["y2"]))) <= 10


def test_challenge_puzzles() -> None:
    rng = random.Random(5)
    for cid in CHALLENGES:
        if cid == "ai_multi":
            continue
        spec, doc = SPECS[cid], content.concept(cid)
        for key in ("title", "plan", "templates", "hints", "steps", "misconceptions", "think"):
            assert doc.get(key), (cid, key)
        for spice in (1, 2, 3):
            for _ in range(30):
                p = spec.pick(spice, rng)
                for wrong in spec.wrong(p).values():
                    assert wrong != spec.answer(p), (cid, p)


def test_numbers_the_child_asks_for() -> None:
    assert from_numbers("sq_grow_to", [5, 5, 144]) == {"n": 5, "m": 12, "N": 144}
    assert from_numbers("sq_rect2sq", [8, 3]) == {"r": 3, "c": 8}
    assert from_numbers("sq_nearest", [50]) == {"N": 50, "lo": 7, "hi": 8}
    assert from_numbers("sq_nearest", [49]) is None
    assert fit("sq_rect2sq", [8, 3]) == {"r": 3, "c": 8}
    assert fit("sq_area", [7]) == {"n": 7}
    assert fit("sq_area", [99]) is None


@pytest.mark.parametrize("grade", [7, 8, 9])
def test_designed_problem_follows_the_class(grade: int) -> None:
    token = MULTI_GRADE.set(grade)
    try:
        for seed in range(20):
            p = SPECS["ai_multi"].pick(2, random.Random(seed))
            assert len(p["steps"]) >= 2 and SPECS["ai_multi"].answer(p) == p["answer"]
            assert check("ai_multi", p, p["answer"])["result"] == "correct"
            assert all_facts("ai_multi", p)["n_steps"] == str(len(p["steps"]))
    finally:
        MULTI_GRADE.reset(token)


def test_every_basics_ladder_is_solvable() -> None:
    assert set(SPECS) - {"ai_multi"} <= set(BASICS)
    for title, make in BASICS.values():
        steps = make()
        assert len(steps) == 3 and title
        for step in steps:
            assert step["kind"] in ("number", "point", "plot", "choice")
            assert step["answer"] is not None


def test_every_diagnosis_names_a_real_mistake() -> None:
    rng = random.Random(2)
    for cid, known in DIAGNOSE.items():
        keys: set[str] = set()
        for _ in range(40):
            keys |= set(SPECS[cid].wrong(SPECS[cid].pick(2, rng)))
        assert set(known) <= keys, cid
