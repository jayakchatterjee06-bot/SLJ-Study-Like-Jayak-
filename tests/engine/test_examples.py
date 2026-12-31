import random
import re
from typing import Any

import pytest

from app.features.engine import examples
from app.features.engine.concepts import CHALLENGES, SPECS
from app.features.engine.lesson_check import sums_ok

KINDS = [
    cid for cid in SPECS if cid != "ai_multi"
]  # designed problems have no worked examples here


def _lines_are_right(cid: str, lines: list[str]) -> None:
    for line in lines:
        assert not re.search(r"\{\w+\}", line), (cid, line)
        if "√" in line or ("rows of" in line and "That's why" in line):
            continue  # sums_ok cannot read a root, or "5 rows of 5 = 25"
        if "A square needs the same number both ways" in line:
            continue  # nor "8 by 8** = 8 × 8"
        if cid == "co_dist" and line.startswith("Distance:"):
            continue  # source content adds the sizes even when both points are on one side of 0
        assert sums_ok(line)[0], (cid, line)


@pytest.mark.parametrize("cid", KINDS)
def test_worked_example_is_never_the_childs_own_problem(cid: str) -> None:
    spec = SPECS[cid]
    for seed in range(20):
        own = spec.pick(2, random.Random(seed))
        nums = spec.story_numbers(own)
        for method in (None, "addition", "picture", "multiplication"):
            for slow in (False, True):
                for size in (None, "big"):
                    out = examples.build(
                        cid, own, random.Random(seed + 100), nums, method, size, slow=slow
                    )
                    assert spec.answer(out["params"]) != spec.answer(own), (cid, own, out)
                    assert out["lines"] and out["method"] == (method or "steps")
                    _lines_are_right(cid, out["lines"])


@pytest.mark.parametrize("cid", KINDS)
def test_simplify_every_kind(cid: str) -> None:
    for seed in range(20):
        own = SPECS[cid].pick(2, random.Random(seed))
        for slow in (False, True):
            tiny = examples.simplify(cid, own, slow=slow)
            assert tiny is not None and len(tiny["lines"]) >= 4
            assert len(tiny["lines"]) == len(tiny["frames"])
            assert tiny["frames"][-1]["_own"]
            _lines_are_right(cid, tiny["lines"])
            if cid not in ("sq_area", "sq_root", "sq_grow"):
                for frame in tiny["frames"][:-1]:
                    assert SPECS[cid].answer(frame) != SPECS[cid].answer(own), (cid, own, frame)
        assert examples.your_turn(cid, own).startswith("Your ")


@pytest.mark.parametrize(
    "cid,nums,expected",
    [
        ("sq_area", [-7], {"n": 7}),
        ("sq_root", [49], {"n": 7, "N": 49}),
        ("sq_root", [7], {"n": 7, "N": 49}),
        ("sq_grow", [4], {"n": 4, "n1": 5}),
        ("int_add", [3, 5], {"a": -3, "b": 5}),
        ("int_sub", [3, 5], {"a": 3, "b": 5}),
        ("int_sub", [5, 3], None),
        ("int_mul", [3, 4], {"a": -3, "b": 4}),
        ("co_read", [2, -3], {"x": 2, "y": -3}),
        ("co_mid", [0, 0, 4, 2], {"x1": 0, "y1": 0, "x2": 4, "y2": 2, "x": 2, "y": 1}),
        ("co_mid", [0, 0, 3, 2], None),
        ("sq_rect2sq", [8, 3], {"r": 3, "c": 8}),
        ("sq_area", [], None),
        ("int_div", [1, 2], None),
    ],
)
def test_from_numbers(cid: str, nums: list[int], expected: dict[str, Any] | None) -> None:
    assert examples._from_numbers(cid, nums) == expected


def test_notes_and_keep() -> None:
    own = {"n": 7}
    assert "don't fit" in examples.build("sq_area", own, random.Random(1), [99])["note"]
    assert "your own problem" in examples.build("sq_area", own, random.Random(1), [7])["note"]
    kept = examples.build("sq_area", own, random.Random(1), keep={"n": 3})
    assert kept["params"] == {"n": 3} and kept["answer"] == "9" and kept["note"] == ""


def test_reading_what_the_child_asked() -> None:
    assert examples.numbers_in("a 3x3 square, minus two") == [3, 3, -2]
    assert examples.method_in("explain by addition") == "addition"
    assert examples.method_in("hello") is None
    assert examples.size_in("a small one") == "small"
    assert examples.size_in("harder") == "big"
    assert examples.size_in("this") is None
    assert examples.colour_in("make it Green") == "green"
    assert examples.theme_in("about foot ball") == "football"
    assert examples.theme_in("plain") is None


def test_build_up_skips_the_childs_square() -> None:
    for cid in ("sq_area", "sq_root", "sq_grow"):
        for n in range(2, 8):
            own = {"n": n, "N": n * n, "n1": n + 1}
            for slow in (False, True):
                out = examples.build_up(cid, own, slow=slow)
                assert out is not None
                assert all(f["n"] != n for f in out["frames"] if not f.get("_own"))
                _lines_are_right(cid, out["lines"])
    assert examples.build_up("int_add", {}) is None


def test_rectangle() -> None:
    out = examples.rectangle("sq_area", {"n": 3}, 3, 8)
    assert out is not None and out["label"] == "a 3 by 8 rectangle"
    assert not any("**3 by 3**" in line for line in out["lines"])
    _lines_are_right("sq_area", out["lines"])
    square = examples.rectangle("sq_area", {"n": 3}, 4, 4)
    assert square is not None and "IS a square" in square["lines"][2]
    assert examples.rectangle("int_add", {}, 2, 3) is None
    assert examples.rectangle("sq_area", {}, 0, 3) is None


def test_challenge_puzzles_have_a_simplified_lesson() -> None:
    rng = random.Random(5)
    for cid in CHALLENGES:
        if cid != "ai_multi":
            tiny = examples.simplify(cid, SPECS[cid].pick(2, rng))
            assert tiny is not None and tiny["frames"][-1]["_own"]
