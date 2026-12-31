import json
import random
import re
from collections.abc import Callable
from typing import Any

import pytest

from app.features.engine import composer
from app.features.engine.llm import ModelError

WORLD = {"place": "at the cricket ground"}


class FakeModel:
    def __init__(self, reply: Callable[[str], str]) -> None:
        self.reply = reply
        self.calls: list[tuple[str, str, int, bool]] = []

    def complete(self, system: str, user: str, *, max_tokens: int = 700, json: bool = False) -> str:
        self.calls.append((system, user, max_tokens, json))
        return self.reply(system)


GOOD = {
    "title": "Stadium tiles",
    "story": "A square stage has 18 tiles on each side, then a border makes it 20 on each side.",
    "question": "How many tiles are on the bigger stage?",
    "steps": [{"say": "Side", "calc": "18 + 2"}, {"say": "Tiles", "calc": "s1 * s1"}],
    "answer_calc": "s2",
}
BAD = {**GOOD, "steps": [{"say": "Side", "calc": "18 + 2"}, {"say": "Tiles", "calc": "s1 * 4"}]}


def answer_in(text: str, ans: int) -> bool:
    return bool(re.search(rf"(?<![\d.\-]){re.escape(str(ans))}(?!\.?\d)", text))


@pytest.mark.parametrize(
    "calc,results,expected",
    [
        ("3 + 4", [], 7),
        ("s1 * 2", [5], 10),
        ("(s1 + 3)^2", [2], 25),
        ("sqrt(144)", [], 12),
        ("√(s1)", [81], 9),
        ("sqrt(sqrt(16) * 4)", [], None),  # as in Quest: nested roots are refused
        ("sqrt(sqrt(81))", [], None),
        ("sqrt(3^2 + 4^2)", [], 5),
        ("sqrt(50)", [], None),
        ("s2 + 1", [1], None),
        ("7 / 2", [], None),
        ("1000 * 1000", [], None),
        ("2^3", [], None),
        ("abs(1)", [], None),
        ("1 + " * 40 + "1", [], None),
    ],
)
def test_evaluate(calc: str, results: list[int], expected: int | None) -> None:
    assert composer.evaluate(calc, results) == expected


def test_evaluate_refuses_a_power_written_with_two_stars() -> None:
    """SLJ's own guard: "12**2" would otherwise be read as 122 (the reader drops "**")."""
    assert composer.evaluate("12**2", []) is None
    assert composer.evaluate("12^2", []) == 144
    plan = {
        "title": "Stars", "story": "A square has 12 tiles on each side.", "question": "How many?",
        "steps": [{"say": "Square it.", "calc": "12**2"}, {"say": "Add one.", "calc": "s1 + 1"}],
        "answer_calc": "s2",
    }  # fmt: skip
    prob, why = composer.validate(plan, [])
    assert prob is None and "arithmetic" in why


def test_evaluate_refuses_non_text() -> None:
    bad: Any = 5
    assert composer.evaluate(bad, []) is None


def test_validate_accepts_and_works_out_every_value() -> None:
    prob, why = composer.validate(GOOD, [])
    assert why == "" and prob and prob["answer"] == 400
    assert [s["value"] for s in prob["steps"]] == [20, 400]
    prob, _ = composer.validate({**GOOD, "answer_calc": "s2 - 1"}, [])
    assert prob and prob["answer"] == 399 and prob["steps"][-1]["value"] == 399


FOUR = [{"say": "a", "calc": "1 + 1"}] * 4


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"title": ""}, "needs a title"),
        ({"steps": [GOOD["steps"]]}, "needs a title"),
        ({"story": "word " * 91}, "too long"),
        ({"question": "word " * 36}, "too long"),
        ({"story": "Tell me your phone number."}, "personal details"),
        ({"steps": [{"calc": "1 / 3"}, {"calc": "s1"}]}, "step isn't whole-number"),
        ({"answer_calc": "x"}, "final answer isn't"),
        ({"story": "There are 400 tiles."}, "story gives the answer away"),
        (
            {"steps": [{"say": "Side", "calc": "18 + 2"}, {"say": "It is 400", "calc": "s1 * s1"}]},
            "a step gives the answer away",
        ),
        ({"steps": "ab"}, "could not read the design"),
    ],
)
def test_validate_rejections(change: dict[str, Any], reason: str) -> None:
    prob, why = composer.validate({**GOOD, **change}, [])
    assert prob is None and reason in why


def test_validate_rejects_a_repeat_and_allows_four_steps_plus_a_total() -> None:
    assert composer.validate(GOOD, ["stadium  TILES!"]) == (
        None,
        "repeats a problem they've just seen",
    )
    prob, _ = composer.validate({**GOOD, "steps": FOUR, "answer_calc": "s4 + 1"}, [])
    assert prob and len(prob["steps"]) == 5


@pytest.mark.parametrize("grade", [7, 8, 9])
def test_engine_compose_is_always_valid(grade: int) -> None:
    rng = random.Random(grade)
    for _ in range(200):
        prob = composer.engine_compose(grade, WORLD, [], rng)
        assert 2 <= len(prob["steps"]) <= composer.MAX_STEPS + 1
        assert prob["steps"][-1]["value"] == prob["answer"]
        if abs(prob["answer"]) > 9:
            assert not answer_in(prob["story"], prob["answer"])
        again, why = composer.validate({**prob, "answer_calc": str(prob["answer"])}, [])
        assert again, why


def test_engine_compose_follows_the_ask_and_avoids_recent_titles() -> None:
    rng = random.Random(4)
    assert (
        composer.engine_compose(8, WORLD, [], rng, "difference of squares")["title"]
        == "Difference of two squares"
    )
    recent = ["A cold night, three changes"]
    for _ in range(20):
        assert composer.engine_compose(7, WORLD, recent, rng)["title"] == "Penalty rounds"
    assert composer.engine_compose(6, WORLD, [], rng)["answer"] is not None


def test_asked_kind() -> None:
    assert composer.asked_kind("a ladder one") is composer._sq_ladder
    assert composer.asked_kind("sum of squares") is composer._sq_grid
    assert composer.asked_kind("something") is None
    assert composer.asked_kind("") is None


@pytest.mark.parametrize(
    "cid",
    [
        "sq_multiplier",
        "sq_root",
        "sq_nearest",
        "sq_count",
        "sq_area",
        "sq_units",
        "sq_grow",
        "sq_oddsum",
        "int_add",
        "int_mul",
        "co_read",
        "co_mid",
    ],
)
def test_harder_same_kind(cid: str) -> None:
    rng = random.Random(11)
    for _ in range(30):
        prob = composer.harder_same_kind(cid, {}, WORLD, rng)
        if prob is None:  # the validator may refuse a draw whose numbers give the answer away
            continue
        assert prob["steps"][-1]["value"] == prob["answer"]
    assert composer.harder_same_kind(cid, {}, WORLD, random.Random(1))


def test_harder_same_kind_unknown() -> None:
    assert composer.harder_same_kind("zz_other", {}, WORLD, random.Random(1)) is None
    assert set(composer.IDEA.values()) >= {"sq_grow", "co_rect"}


def test_pretty() -> None:
    assert composer.pretty("s1 - 5 * 12", [17]) == "17 − 5 × 12"
    assert composer.pretty("sqrt(s2)", [1, 100]) == "√100"
    assert composer.pretty("(s1 + 3)^2", [12]) == "(12 + 3)²"
    assert composer.pretty("3 * s1", [-4]) == "3 × (-4)"
    assert composer.pretty("s3 / 2", [1]) == "s3 ÷ 2"
    assert (
        composer.pretty("2", [], "Break 72 into prime factors")
        == "72 = (2×2) × (3×3) × 2 → left over"
    )
    assert (
        composer.pretty("6", [], "Break 150 into prime factors")
        == "150 = (5×5) × 2 × 3 → left over: 2 × 3"
    )
    assert composer.pretty("1", [], "Break 36 into prime factors").endswith("nothing left over, so")


def test_sibling_is_same_kind_with_new_numbers() -> None:
    rng = random.Random(5)
    prob = composer.engine_compose(7, WORLD, [], rng)
    twin = composer.sibling(prob, WORLD, rng)
    assert twin and twin["title"] == prob["title"] and twin["story"] != prob["story"]
    assert twin["answer"] != prob["answer"]
    kin = composer.harder_same_kind("sq_area", {}, WORLD, rng)
    assert kin
    twin = composer.sibling({**kin, "kin": "sq_area"}, WORLD, rng)
    assert twin and twin["title"] == kin["title"]
    assert composer.sibling({"title": "none", "answer": 0, "story": ""}, WORLD, rng) is None


def compose(model: FakeModel | None) -> tuple[dict[str, Any] | None, list[str]]:
    return composer.ai_compose(model, 8, "CBSE", "Squares", "harder", "", [], "", random.Random(1))


def test_ai_compose_accepts_a_good_design() -> None:
    model = FakeModel(lambda s: json.dumps({"ok": True} if "You check a Class" in s else GOOD))
    prob, notes = compose(model)
    assert prob and prob["answer"] == 400 and "AI designed **Stadium tiles**" in notes[0]
    assert [(c[1], c[2], c[3]) for c in model.calls] == [
        ("Design the problem now.", 700, True),
        ("Check it now.", 200, True),
    ]


def test_gpt_reviewer_sends_back_a_puzzle_whose_steps_dont_fit_the_story() -> None:
    """From the real run: GPT used the tile COUNT where the story needed the SIDE; the sums were right, the logic wasn't."""
    designs: list[str] = []

    def reply(system: str) -> str:
        if "You check a Class" in system:
            return json.dumps(
                {"ok": False, "problem": "step 2 should square the side"}
                if "= 80" in system
                else {"ok": True}
            )
        designs.append(system)
        return json.dumps(BAD if len(designs) == 1 else GOOD)

    prob, notes = compose(FakeModel(reply))
    assert prob and prob["answer"] == 400 and any("GPT check" in n for n in notes)
    assert "A previous design was wrong" in designs[1]


def test_ai_compose_rejected_then_engine_fallback() -> None:
    prob, notes = compose(FakeModel(lambda s: json.dumps({"title": "x"})))
    assert prob is None and len(notes) == 2 and all("rejected by the engine" in n for n in notes)
    assert composer.engine_compose(8, WORLD, [], random.Random(1))


def test_ai_compose_when_the_model_fails_or_is_missing() -> None:
    def boom(_system: str) -> str:
        raise ModelError("busy")

    assert compose(FakeModel(boom)) == (None, ["AI design failed (ModelError)"] * 2)
    assert compose(FakeModel(lambda s: "no json here")) == (
        None,
        ["AI design failed (AttributeError)"] * 2,
    )
    assert compose(None) == (None, ["no AI: the engine builds it"])


def test_review_keeps_the_design_when_the_check_itself_fails() -> None:
    prob, _ = composer.validate(GOOD, [])
    assert prob

    def boom(_system: str) -> str:
        raise ModelError("busy")

    for model in (FakeModel(boom), FakeModel(lambda s: "odd"), FakeModel(lambda s: "{bad}"), None):
        assert composer.review(model, 8, prob) == (True, "")
    assert composer.review(FakeModel(lambda s: '{"ok": false}'), 8, prob) == (
        False,
        "the steps don't match the story",
    )
