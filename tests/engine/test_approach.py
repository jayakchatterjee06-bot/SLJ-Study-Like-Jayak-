import json
import math
import random
import re
from typing import Any

import pytest

from app.features.engine import approach as A
from app.features.engine.concepts import SPECS, show
from app.features.engine.lesson_check import sums_ok
from app.features.engine.llm import ModelError

KINDS = sorted(A.PLANS)
VERDICTS = ("best", "works", "partly", "wrong")
DEMO = re.compile(
    r"Try that plan on (.+?): it gives \*\*(.+?)\*\*, but the real answer is \*\*(.+?)\*\*"
)


def _leak(cid: str, p: dict[str, Any], prob: dict[str, Any], text: str) -> bool:
    return any(
        re.search(r, re.sub(r"\*+", "", text).replace("−", "-")) for r in A._leaks(cid, p, prob)
    )


def _prob(cid: str, p: dict[str, Any]) -> dict[str, Any]:
    return {"story": "", "question": " ".join(map(str, SPECS[cid].story_numbers(p)))}


def _solve(cid: str, desc: str) -> str:
    """Work out the question named in a demonstration, without the engine."""
    n = [int(x) for x in re.findall(r"-?\d+", desc.replace("−", "-"))]
    if cid == "sq_area":
        return str(n[0] * n[1])
    if cid == "sq_units":
        return str(n[0] ** 2 % 10)
    if cid == "sq_root":
        return str(math.isqrt(n[0]))
    if cid == "sq_grow":
        return str(n[2] ** 2 - n[0] ** 2)
    if cid == "sq_oddsum":
        return str(sum(range(1, n[-1] + 1, 2)))
    if cid == "sq_count":
        return str(sum(1 for k in range(1, 1000) if n[0] <= k * k <= n[1]))
    if cid == "sq_multiplier":
        return str(next(m for m in range(1, n[0] + 1) if math.isqrt(n[0] * m) ** 2 == n[0] * m))
    if cid in ("int_add", "int_mul", "int_sub", "int_div", "int_diff"):
        a, b = n[0], n[1]
        if cid == "int_add":
            return str(a + b)
        if cid == "int_mul":
            return str(a * b)
        if cid == "int_sub":
            return str(a - b)
        if cid == "int_div":
            return str(a // b)
        return str(b - a)
    if cid == "int_missing":
        return str(n[1] - n[0])
    if cid == "co_mid":
        return f"({(n[0] + n[2]) // 2}, {(n[1] + n[3]) // 2})"
    assert cid == "co_reflect", cid
    x, y = n[0], n[1]
    return f"({x}, {-y})" if "x-axis" in desc else f"({-x}, {y})"


# ---------- ported from test_v54.py ----------
def test_every_plan_reply_is_safe_and_every_wrong_plan_is_shown_failing_correctly() -> None:
    rng = random.Random(3)
    for cid in A.PLANS:
        for sp in (1, 2, 3):
            for _ in range(25):
                p = SPECS[cid].pick(sp, rng)
                prob = {"story": "", "question": " ".join(map(str, SPECS[cid].story_numbers(p)))}
                opts = A.options(cid, p, prob, rng)
                assert len(opts) >= 2, cid
                for ex in [None] + [
                    a["id"] for a in A.PLANS[cid] if a["verdict"] != "best"
                ]:  # a best plan is always on offer
                    o2 = A.options(cid, p, prob, rng, exclude=ex)
                    offered = [A.by_id(cid, o["id"]) for o in o2]
                    assert any(a and a["verdict"] == "best" for a in offered), (cid, ex)
                    assert all(o["id"] != ex for o in o2), (cid, ex)
                for o in opts:
                    assert not _leak(cid, p, prob, o["label"]), (cid, o)
                for a in A.PLANS[cid]:
                    if a["when"] and not a["when"](p):
                        continue
                    r = A.respond(cid, p, prob, a, rng)
                    assert r["lines"] and r["verdict"] == a["verdict"]
                    assert not _leak(cid, p, prob, r["say"]), (cid, a["id"], r["say"])
                    for ln in r["lines"]:
                        m = DEMO.search(ln)
                        if m:
                            assert m.group(2) != m.group(3)


def test_typed_plans_are_read_right() -> None:
    mid = {"x1": 1, "y1": 2, "x2": 5, "y2": 6, "x": 3, "y": 4}
    cases: list[tuple[str, dict[str, Any], str, str]] = [
        ("sq_area", {"n": 9}, "i will add the tiles around the edge", "edge"),
        ("sq_area", {"n": 9}, "double it", "double"),
        ("sq_area", {"n": 9}, "9 times 9", "rows"),
        ("sq_area", {"n": 9}, "count them one by one", "count"),
        ("sq_area", {"n": 9}, "multiply rows by columns", "rows"),
        ("sq_units", {"n": 47}, "just square the last digit", "last_only"),
        ("sq_units", {"n": 47}, "work out 47 x 47", "full"),
        ("sq_units", {"n": 47}, "the last digit stays the same", "copy"),
        ("sq_root", {"n": 12, "N": 144}, "divide by 2", "halve"),
        ("sq_root", {"n": 12, "N": 144}, "which number times itself", "try"),
        ("int_add", {"a": -6, "b": 11}, "ignore the minus and add", "sizes"),
        ("int_add", {"a": -6, "b": 11}, "use a number line", "line"),
        ("int_sub", {"a": 3, "b": 8}, "8 - 3", "swap"),
        ("co_mid", mid, "add them up", "nohalf"),
        ("co_mid", mid, "average the x and y", "avg"),
        ("co_read", {"x": 3, "y": -2}, "y first then across", "swap"),
    ]
    for cid, p, text, want in cases:
        got = A.match(cid, p, text)
        assert got and got["id"] == want, (cid, text, got and got["id"])


def test_typed_plans_ignore_case_and_read_a_real_minus() -> None:
    got = A.match("sq_area", {"n": 9}, "DOUBLE IT")
    assert got and got["id"] == "double"
    got = A.match("int_sub", {"a": 3, "b": 8}, "8 − 3")
    assert got and got["id"] == "swap"
    assert A.match("sq_area", {"n": 9}, "banana") is None
    assert A.match("nothing", {}, "double it") is None


# ---------- every kind x spice x seeds ----------
@pytest.mark.parametrize("cid", KINDS)
def test_options_and_replies_for_every_kind(cid: str) -> None:
    assert A.has(cid)
    for sp in (1, 2, 3):
        for seed in range(20):
            rng = random.Random(seed)
            p = SPECS[cid].pick(sp, rng)
            prob = _prob(cid, p)
            opts = A.options(cid, p, prob, rng)
            assert 2 <= len(opts) <= 4
            assert len({o["id"] for o in opts}) == len(opts)
            for plan in A.PLANS[cid]:
                if plan["when"] and not plan["when"](p):
                    continue
                r = A.respond(cid, p, prob, plan, rng)
                assert r["verdict"] in VERDICTS and r["verdict"] == plan["verdict"]
                assert r["plan"] == plan["id"] and r["mis"] == plan["mis"]
                assert r["lines"] and r["say"] == " ".join(r["lines"])
                for line in r["lines"]:
                    assert not _leak(cid, p, prob, line), (cid, plan["id"], line)
                    assert sums_ok(line.replace("−", "-"))[0], (cid, plan["id"], line)


@pytest.mark.parametrize("cid", KINDS)
def test_demonstrations_use_other_numbers_and_true_arithmetic(cid: str) -> None:
    seen = 0
    for sp in (1, 2, 3):
        for seed in range(20):
            rng = random.Random(seed)
            own = SPECS[cid].pick(sp, rng)
            for plan in A.PLANS[cid]:
                if plan["verdict"] not in ("wrong", "partly") or not plan["mis"]:
                    continue
                line = A.demo(cid, plan["mis"], own, rng)
                if line is None:
                    continue
                m = DEMO.search(line)
                assert m, line
                desc, wrong, right = m.groups()
                assert cid in A.DESC
                assert desc.replace("−", "-") != A.DESC[cid](own)
                assert right.replace("−", "-") == _solve(cid, desc), line
                assert right != wrong
                own_answer = show(SPECS[cid].answer(own))
                assert own_answer not in (right.replace("−", "-"), wrong.replace("−", "-"))
                seen += 1
    wants_demo = cid in A.DESC and any(
        a["mis"] and a["verdict"] in ("wrong", "partly") for a in A.PLANS[cid]
    )
    assert bool(seen) == wants_demo


def test_by_id_and_has() -> None:
    for cid, plans in A.PLANS.items():
        for plan in plans:
            assert A.by_id(cid, plan["id"]) is plan
        assert A.by_id(cid, "nope") is None
    assert A.by_id("nothing", "rows") is None
    assert not A.has("nothing")


def test_safe_drops_only_the_sentence_that_gives_the_answer_away() -> None:
    p, prob = {"n": 9}, {"story": "", "question": "A floor 9 by 9."}
    assert A.safe("Rows times columns. That gives **81** tiles. Try it!", "sq_area", p, prob) == (
        "Rows times columns. Try it!"
    )
    assert A.safe("It is 81.", "sq_area", p, prob) == ""
    assert A.safe("There are 181 or 8.15 things.", "sq_area", p, prob) == (
        "There are 181 or 8.15 things."
    )
    mid = {"x1": 1, "y1": 2, "x2": 5, "y2": 6, "x": 3, "y": 4}
    assert A.safe("Go to (3, 4). Good.", "co_mid", mid, {"question": "midpoint"}) == "Good."


# ---------- judge: the AI reads a plan the engine doesn't know ----------
class _Judge:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.seen: list[tuple[str, str, int, bool]] = []

    def complete(self, system: str, user: str, *, max_tokens: int = 700, json: bool = False) -> str:
        self.seen.append((system, user, max_tokens, json))
        return self.reply


class _Broken:
    def complete(self, system: str, user: str, *, max_tokens: int = 700, json: bool = False) -> str:
        raise ModelError("busy")


P = {"n": 13}
PROB = {"story": "", "question": "A square floor is 13 tiles by 13 tiles. How many tiles?"}


def _judge(model: _Judge | _Broken | None, text: str = "L shapes") -> dict[str, Any] | None:
    return A.judge(model, 8, random.Random(1), "sq_area", P, PROB, text)


def test_gpt_judges_a_plan_the_engine_does_not_know_and_never_gives_the_answer() -> None:
    model = _Judge(
        json.dumps(
            {
                "match": None,
                "verdict": "works",
                "better": "rows",
                "reply": "Splitting the floor into strips works fine. That gives 169 tiles. Rows times columns is quicker.",
            }
        )
    )
    r = _judge(model, 'I\'ll cut the floor into "L" shapes')
    assert r is not None
    assert r["verdict"] == "works" and r["plan"] == "gpt" and r["mis"] is None
    assert "Splitting" in r["say"] and "169" not in r["say"]
    assert "Faster: **Rows × tiles in each row (13 × 13)**." in r["lines"]
    assert r["go"] == "Go for it! ▶" and r["source"] == "GPT judged the plan (checked: no answer)"
    system, user, max_tokens, as_json = model.seen[0]
    assert "NEVER give" in system and "169" not in system and "Class 8" in system
    assert "into 'L' shapes" in system
    assert user == 'I\'ll cut the floor into "L" shapes' and max_tokens == 300 and as_json


def test_judge_long_plan_is_cut() -> None:
    model = _Judge("{}")
    assert _judge(model, "x" * 1000) is None
    assert model.seen[0][1] == "x" * 300


def test_judge_reply_that_only_gives_the_answer_is_rejected() -> None:
    reply = json.dumps({"verdict": "best", "reply": "The answer is 169 tiles."})
    assert _judge(_Judge(reply)) is None


def test_judge_wrong_verdict_offers_no_better_plan() -> None:
    reply = json.dumps(
        {"verdict": "wrong", "better": "rows", "reply": "Those shapes leave gaps in the floor."}
    )
    r = _judge(_Judge("Here you go: " + reply))
    assert r is not None and r["go"] == "Pick another plan" and len(r["lines"]) == 2


def test_judge_match_uses_the_engines_own_reply() -> None:
    r = _judge(_Judge(json.dumps({"match": "double", "verdict": "best", "reply": "169!"})))
    assert r is not None
    assert r["plan"] == "double" and r["verdict"] == "wrong"
    assert r["source"] == "GPT matched it to a known plan"
    assert "169" not in r["say"]


@pytest.mark.parametrize(
    "reply",
    [
        "no json here",
        "{not json}",
        "",
        json.dumps({"verdict": "unclear", "reply": "I am not sure what you mean."}),
        json.dumps({"verdict": "best", "reply": "Short."}),
        json.dumps({"reply": "A long enough reply but no verdict."}),
    ],
)
def test_judge_unreadable_or_unusable_reply(reply: str) -> None:
    assert _judge(_Judge(reply)) is None


def test_judge_model_error_and_no_model() -> None:
    assert _judge(_Broken()) is None
    assert _judge(None) is None
