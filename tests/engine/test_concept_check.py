"""The concept check: understanding questions, made and marked by the engine."""

import json
import random
from typing import Any

import pytest

from app.features.engine import concept_check as cc
from app.features.engine.concepts import SPECS

GRADES = (7, 8, 9)
FORMS = [*cc.FORMS, "compare", "whatif"]
SEEDS = range(20)
PUBLIC_KEYS = {
    "id",
    "form",
    "idea",
    "prompt",
    "ask",
    "options",
    "steps",
    "placeholder",
    "picture",
    "label",
}
PICKED = ("tricky", "picture", "reverse", "compare", "whatif")


def _items(grade: int, seed: int, forms: list[str] | None = None) -> list[dict[str, Any]]:
    return cc.build(grade, None, None, [], random.Random(seed), forms=forms)


def _check_browser_view(item: dict[str, Any]) -> None:
    pub = cc.public(item)
    assert not any(k.startswith("_") for k in pub), pub
    assert set(pub) <= PUBLIC_KEYS
    assert pub["label"] and pub["prompt"] and pub["id"]
    text = json.dumps(pub, ensure_ascii=False)
    if item["form"] in PICKED:
        assert item["_why"] not in text
    if item["form"] == "mistake":
        assert pub["options"] == ["No mistake"]  # the reasons are only sent after the line
        # the teacher's own worked lines may use the words of a mix-up ('left is smaller'), so look outside them
        rest = json.dumps({k: v for k, v in pub.items() if k != "steps"}, ensure_ascii=False)
        if item["_reason"]:
            assert item["_reason"] not in rest and item["_why"] not in text


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("grade", GRADES)
def test_every_form_and_grade_builds_and_hides_the_answer(grade: int, form: str) -> None:
    for seed in SEEDS:
        items = _items(grade, seed, [form])
        assert len(items) == 1
        _check_browser_view(items[0])


@pytest.mark.parametrize("grade", GRADES)
def test_the_default_check_has_five_questions_that_mark(grade: int) -> None:
    for seed in SEEDS:
        items = _items(grade, seed)
        assert len(items) == 5
        for it in items:
            _check_browser_view(it)
            if it["form"] in PICKED:
                assert it["_answer"] in it["options"]
                assert cc.mark(it, it["_answer"])["ok"] is True
                wrong = next(o for o in it["options"] if o != it["_answer"])
                res = cc.mark(it, wrong)
                assert res["ok"] is False and res["why"]


@pytest.mark.parametrize("form", PICKED)
def test_picked_forms_mark_right_and_wrong(form: str) -> None:
    seen = 0
    for grade in GRADES:
        for seed in SEEDS:
            for it in _items(grade, seed, [form]):
                seen += 1
                assert cc.mark(it, it["_answer"])["ok"] is True
                for wrong in (o for o in it["options"] if o != it["_answer"]):
                    res = cc.mark(it, wrong)
                    assert res["ok"] is False and res["answer"] == it["_answer"]
    assert seen == len(GRADES) * len(SEEDS)


def test_whatif_over_every_kind() -> None:
    rng = random.Random(1)
    for cid in (k for k in SPECS if k != "ai_multi"):
        for _ in range(10):
            it = cc.whatif(cid, rng, SPECS[cid].pick(2, rng))
            if it is None:
                continue
            assert it["_answer"] in it["options"] and cc.mark(it, it["_answer"])["ok"]
            assert all(not cc.mark(it, o)["ok"] for o in it["options"] if o != it["_answer"])
    assert cc.whatif("nothing", rng, None) is None


def test_spot_the_mistake_has_one_planted_mistake_or_none() -> None:
    seen_none = seen_line = 0
    for grade in GRADES:
        for seed in range(40):
            for it in _items(grade, seed, ["mistake"]):
                if it["form"] != "mistake":
                    continue
                if it["_line"] == "none":
                    seen_none += 1
                    assert cc.mark(it, "none", "line")["ok"]
                    assert cc.mark(it, "No mistake", "line")["ok"]
                    assert not cc.mark(it, "0", "line")["ok"]
                    continue
                seen_line += 1
                k = it["_line"]
                assert "999" not in " ".join(it["steps"])  # never an internal placeholder
                assert "−−" not in it["steps"][k] and "--" not in it["steps"][k]
                assert 0 <= k < len(it["steps"]) and it["_reason"] in it["_reasons"]
                res = cc.mark(it, str(k), "line")
                assert res["ok"] and res["next"]["options"] and not res["done"]
                res = cc.mark(it, str((k + 1) % len(it["steps"])), "line")
                assert not res["ok"] and res["next"]["options"]
                res = cc.mark(it, it["_reason"], "why")
                assert res["ok"] and str(it["_fix"]) in res["why"] and res["tag"] is None
                res = cc.mark(it, "something else", "why")
                assert not res["ok"] and res["tag"] == it["_reason"]
    assert seen_line > 20 and seen_none > 0


def test_every_invent_task_has_a_working_example() -> None:
    for grade in GRADES:
        for seed in range(60):
            it = cc.invent(grade, random.Random(seed))
            example = cc.example_for(it["_check"])
            ok, why = cc.check_invent(it["_check"], example.split(" = ")[0])
            assert ok, (it["prompt"], example, why)
            ok, why = cc.check_invent(it["_check"], "banana")
            assert not ok and why
            skipped = cc.mark(it, "__skip__")
            assert not skipped["ok"] and skipped["done"] and example in skipped["why"]
            res = cc.mark(it, "banana")
            assert not res["ok"] and res["retry"] and not res["done"]
            res = cc.mark(it, example.split(" = ")[0])
            assert res["ok"] and res["done"] and not res["retry"]


def test_any_valid_invention_is_accepted() -> None:
    for target in range(-9, 10):
        for a in range(-15, 16):
            b = target - a
            typed = f"{cc.minus(a)} + {cc.minus(b)}"
            assert cc.check_invent(("neg_sum", target), typed)[0] is (a < 0 or b < 0), typed
            assert cc.check_invent(("two_neg", target), typed)[0] is (a < 0 and b < 0), typed
    for n in range(1, 200):
        square = int(n**0.5) ** 2 == n
        assert cc.check_invent(("square_between", (20, 45)), str(n))[0] is (square and 20 < n < 45)
        assert cc.check_invent(("square_ends", 6), str(n))[0] is (square and n % 10 == 6)
    for x in range(-4, 5):
        for y in range(-4, 5):
            for q, (sx, sy) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)], 1):
                assert cc.check_invent(("quadrant", q), f"({x}, {y})")[0] is (x * sx > 0 < y * sy)
            typed = f"({x}, {y}) and ({2 - x}, {-4 - y})"
            assert cc.check_invent(("midpoint", (1, -2)), typed)[0] is ((x, y) != (1, -2)), typed


@pytest.mark.parametrize(
    "spec,typed",
    [
        (("neg_sum", 4), "4"),
        (("neg_sum", 4), "-3 + 8"),
        (("neg_sum", 4), ""),
        (("two_neg", -5), "-7 + 2"),
        (("square_between", (20, 45)), "30"),
        (("square_ends", 5), "35"),
        (("quadrant", 1), "(0, 4)"),
        (("quadrant", 1), "4"),
        (("midpoint", (0, 0)), "(1, 2)"),
        (("midpoint", (0, 0)), "(1, 2) and (3, 4)"),
        (("unknown", 0), "1"),
    ],
)
def test_invalid_inventions_are_rejected(spec: tuple[str, Any], typed: str) -> None:
    ok, why = cc.check_invent(spec, typed)
    assert not ok and why


def test_building_avoids_the_childs_own_problem() -> None:
    rng = random.Random(3)
    for cid in ("int_add", "sq_area", "co_mid"):
        for _ in range(15):
            own = SPECS[cid].pick(2, rng)
            assert cc._fresh(cid, rng, own) != own


def test_summary_is_by_idea_and_mixups() -> None:
    items = [
        {"id": "a", "idea": "int_add"},
        {"id": "b", "idea": "int_add"},
        {"id": "c", "idea": "int_mul"},
        {"id": "d", "idea": "unnamed"},
    ]
    s = cc.summary(
        items,
        {
            "a": {"ok": True},
            "b": {"ok": False, "tag": "added the signs"},
            "c": {"ok": True},
            "d": {"ok": False, "tag": "added the signs"},
        },
    )
    assert s["right"] == 2 and s["total"] == 4 and s["mixups"] == ["added the signs"]
    assert s["solid"] == ["multiplying integers"]
    assert s["again"] == ["adding to a negative number", "unnamed"]
    assert s["ideas_again"] == ["int_add", "unnamed"]
    assert cc.summary(items, {})["right"] == 0
