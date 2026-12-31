"""The idea before the problem (concept journeys) and more insight after it (squaring, Class 8)."""

import json
import random
import re
from typing import Any

import pytest

from app.features.engine import journey
from app.features.engine.yaml_io import CONTENT_DIR, load

CIDS = ("sq_area", "sq_units", "sq_perfect")
WORLDS: list[str] = [*load(CONTENT_DIR / "stories.yaml"), "default", "unknown"]


def _pick(cid: str, spice: int, rng: random.Random) -> tuple[dict[str, Any], int]:
    """A problem of this kind and its answer, picked as the source's concepts.py picks them."""
    if cid == "sq_area":
        n = rng.randint(*{1: (4, 7), 2: (6, 12), 3: (11, 16)}[spice])
        return {"n": n}, n * n
    if cid == "sq_units":
        while True:
            n = rng.randint(*{1: (12, 29), 2: (21, 69), 3: (103, 989)}[spice])
            if n % 10 in (2, 3, 4, 7, 8, 9):
                return {"n": n}, n * n % 10
    r = rng.randint(*{1: (4, 9), 2: (8, 15), 3: (13, 25)}[spice])
    sq = r * r
    nums = [sq] + [sq + o for o in rng.sample([-3, -2, -1, 1, 2, 3, 4, 5], 2)]
    rng.shuffle(nums)
    return {"a": nums[0], "b": nums[1], "c": nums[2], "r": r}, sq


def _whole(n: object, text: str) -> re.Match[str] | None:
    return re.search(rf"(?<![\d.]){re.escape(str(n))}(?!\d|\.\d)", re.sub(r"\*+", "", text))


def _blob(x: object) -> str:
    return json.dumps(x, ensure_ascii=False)


def _build(
    cid: str,
    own: dict[str, Any] | None,
    answer: object,
    world: str,
    rng: random.Random,
    start: str | None = None,
) -> dict[str, Any]:
    j = journey.build(cid, own, answer, world, rng, start=start)
    assert j is not None
    return j


def _questions(j: dict[str, Any]) -> list[dict[str, Any]]:
    qs: list[dict[str, Any]] = []
    for s in j["steps"]:
        qs += s.get("builds", []) + s.get("items", []) + s.get("lenses", [])
        if s.get("predict"):
            qs.append(s["predict"])
        if s.get("options"):
            qs.append(s)
    return qs


def test_has() -> None:
    for cid in CIDS:
        assert journey.has(cid)
    assert not journey.has("co_read")
    assert journey.build("co_read", {"x": 1}, (1, 2), "space", random.Random(0)) is None


def test_journeys_never_show_the_childs_answer() -> None:
    # sq_units is left out, as in the source's test: its answer is a single digit.
    rng = random.Random(0)
    for cid in ("sq_area", "sq_perfect"):
        for spice in (1, 2, 3):
            for _ in range(40):
                own, answer = _pick(cid, spice, rng)
                for w in WORLDS:
                    j = _build(cid, own, answer, w, rng)
                    assert not _whole(answer, _blob(j)), (cid, own, w, answer)


@pytest.mark.parametrize("cid", CIDS)
@pytest.mark.parametrize("world", WORLDS)
def test_every_journey_in_every_world(cid: str, world: str) -> None:
    for seed in range(30):
        rng = random.Random(seed)
        own, answer = _pick(cid, 1 + seed % 3, rng)
        j = _build(cid, own, answer, world, rng)
        assert j["cid"] == cid and j["title"] and j["go"] and j["steps"]
        qs = _questions(j)
        assert qs
        for q in qs:
            assert q["answer"] in q["options"], q
            if cid != "sq_units":
                assert str(answer) not in q["options"], (own, q)
        if cid == "sq_area":
            # none of the questions is about the child's own square
            n = own["n"]
            assert not _whole(answer, _blob(j)), (own, world)
            build = next(s for s in j["steps"] if s["type"] == "build")
            assert n not in [b["n"] for b in build["builds"]] + [build["predict"]["n"]]
            lenses = next(s for s in j["steps"] if s["type"] == "lenses")["lenses"]
            for lz in lenses:
                if lz["id"] != "growing":
                    side = int(lz["answer"])
                    if lz["id"] != "backwards":
                        side = int(side**0.5)
                    assert side != n, (own, lz)
            hook = j["steps"][0]
            assert not _whole(n, hook["text"]), (own, world, hook["text"])
        elif cid == "sq_units":
            # the worked squares are never the child's (the fixed text mentions 98 and 64)
            notice = next(s for s in j["steps"] if s["type"] == "notice")
            assert not _whole(own["n"], _blob(notice["lines"])), (own, world)
        else:
            for x in (own["a"], own["b"], own["c"], answer):
                assert not _whole(x, _blob(j)), (own, world, x)


def test_lens_maths_is_right() -> None:
    for seed in range(30):
        rng = random.Random(seed)
        own, answer = _pick("sq_area", 2, rng)
        for s in _build("sq_area", own, answer, "cricket", rng)["steps"]:
            for lz in s.get("lenses", []):
                nums = [int(x) for x in re.findall(r"\d+", lz["text"])]
                if lz["id"] in ("arrange", "area", "screens"):
                    assert int(lz["answer"]) == nums[0] ** 2
                if lz["id"] == "backwards":
                    assert int(lz["answer"]) ** 2 == nums[0]


def test_full_journey_order_and_short_ones_for_new_kinds() -> None:
    rng = random.Random(2)
    own, answer = _pick("sq_area", 1, rng)
    full = _build("sq_area", own, answer, "space", rng)
    assert [s["type"] for s in full["steps"]] == ["hook", "build", "name", "lenses", "payoff"]
    assert full["minutes"] == 3
    part = _build("sq_area", own, answer, "space", rng, start="lenses")
    assert [s["type"] for s in part["steps"]] == ["lenses", "used"]
    assert part["title"] == "Where squaring shows up" and part["minutes"] == 1
    assert part["go"] == "Back to my problem ▶"
    for cid in ("sq_units", "sq_perfect"):
        own, answer = _pick(cid, 1, rng)
        assert len(_build(cid, own, answer, "x", rng)["steps"]) == 3


def test_build_without_a_problem_on_screen() -> None:
    for cid in CIDS:
        assert _build(cid, None, None, "default", random.Random(4))["steps"]


def test_can_square() -> None:
    out = journey.can_square(10)
    assert out["pic"] == {
        "kind": "grid",
        "rows": 3,
        "cols": 3,
        "emoji": "🟦",
        "quads": False,
        "hide_count": True,
        "left": 1,
    }
    assert "3 × 3 = 9" in out["hint"] and "4 × 4 = 16" in out["hint"]
    assert "left" not in journey.can_square(9)["pic"]
    assert "Try numbers times themselves" in journey.can_square(9)["hint"]
    for avoid in ("9", "16", "3", "4"):
        hint = journey.can_square(10, {avoid})["hint"]
        assert "Try numbers times themselves" in hint and "= 9" not in hint


def test_lead_in() -> None:
    for cid, count in (("sq_area", 4), ("sq_units", 3), ("sq_perfect", 3)):
        lines = [journey.lead_in(cid, k) for k in range(count)]
        assert all(lines) and len(set(lines)) == count
        assert journey.lead_in(cid, count) == lines[0]
    assert journey.lead_in("co_read", 0) is None


def test_insights_use_the_solved_numbers() -> None:
    out = journey.insights("sq_area", {"n": 7}, random.Random(3), first=True)
    assert out is not None
    assert len(out["items"]) == 2 and out["used"]
    again = journey.insights("sq_area", {"n": 7}, random.Random(3))
    assert again is not None and "used" not in again
    # the odd-number staircase really adds up
    text = next(
        x
        for seed in range(30)
        for x in (journey.insights("sq_area", {"n": 5}, random.Random(seed)) or {})["items"]
        if "staircase" in x
    )
    assert sum(int(x) for x in re.findall(r"\d+", text.split("=")[0])) == 25
    assert journey.insights("co_read", {"x": 1}, random.Random(0)) is None


@pytest.mark.parametrize("cid", CIDS)
def test_insights_never_show_the_hidden_value(cid: str) -> None:
    rng = random.Random(3)
    for _ in range(300):
        solved, _answer = _pick(cid, rng.randint(1, 3), rng)
        _next, hide = _pick(cid, rng.randint(1, 3), rng)
        out = journey.insights(cid, solved, rng, hide=hide)
        assert out is not None and out["items"]
        for t in out["items"]:
            assert not _whole(hide, t), (solved, hide, t)


def test_insights_fall_back_to_a_line_without_the_next_answer() -> None:
    # every sq_area insight for 1 mentions 1, 2 or 4
    for hide in (1, 2, 4):
        for seed in range(20):
            out = journey.insights("sq_area", {"n": 1}, random.Random(seed), hide=hide)
            assert out is not None
            for t in out["items"]:
                assert not _whole(hide, t), (hide, t)


def test_why_covers_every_kind_with_a_journey() -> None:
    assert set(journey.WHY) == set(CIDS)
    assert all(journey.WHY.values())


def test_hint_for() -> None:
    assert journey.hint_for({"hint": "mine"}) == "mine"
    one = {"pic": {"kind": "grid", "rows": 1, "cols": 1}}
    assert "Count them one by one" in journey.hint_for(one)
    grid = {"pic": {"kind": "grid", "rows": 3, "cols": 3}, "answer": "9"}
    assert "3 rows of 3" in journey.hint_for(grid) and "9" not in journey.hint_for(grid)
    quads = {"pic": {"kind": "grid", "rows": 4, "cols": 4, "quads": True}}
    assert "small squares" in journey.hint_for(quads)
    assert "**not 2 times**" in journey.hint_for(
        {"options": ["2 times", "3 times", "4 times"], "answer": "4 times"}
    )
    assert journey.hint_for(None) == journey.hint_for({"options": ["Yes", "No"], "answer": "No"})
    assert journey.hint_for(None).startswith("Read it again slowly")


@pytest.mark.parametrize("cid", CIDS)
def test_extra_example_is_never_the_childs_problem(cid: str) -> None:
    made = 0
    for seed in range(200):
        rng = random.Random(seed)
        own, answer = _pick(cid, 1 + seed % 3, rng)
        ex = journey.extra_example(cid, {"q": {"n": 3}}, own, answer, rng)
        if ex is None:
            continue
        made += 1
        assert ex["answer"] in ex["options"], ex
        if cid == "sq_area":
            assert ex["n"] not in (3, own["n"])
            assert not _whole(answer, _blob(ex)), (own, ex)
        elif cid == "sq_units":
            assert str(answer) not in ex["options"], (own, ex)
            assert not _whole(f"{own['n']}²", _blob(ex)), (own, ex)
        else:
            for x in (own["a"], own["b"], own["c"], answer):
                assert not _whole(x, _blob(ex)), (own, x, ex)
    assert made > 100


def test_extra_example_gives_none_when_nothing_is_left() -> None:
    every = {"a": 9, "b": 16, "c": 4}
    assert journey.extra_example("sq_perfect", {}, every, 9, random.Random(0)) is None
    for k in (2, 3, 4, 5, 6):
        ex = journey.extra_example("sq_area", {"q": {"n": k}}, {"n": k}, k * k, random.Random(k))
        assert ex is not None and ex["n"] != k
