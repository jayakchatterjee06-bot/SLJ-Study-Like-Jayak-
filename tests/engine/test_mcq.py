"""Four-option questions."""

import random
from decimal import Decimal
from typing import Any

from app.features.engine import mcq


def test_decimal_square_options_are_real_mistakes_and_exactly_one_is_right() -> None:
    rng = random.Random(3)
    for _ in range(200):
        m = mcq.decimal_square(rng)
        assert len(m["options"]) == 4 == len(set(m["options"])) and m["right"] in m["options"]
        d = Decimal(m["q"].split("is ")[1].rstrip("²?"))
        assert Decimal(m["right"]) == d * d
        assert all(Decimal(o) != d * d for o in m["options"] if o != m["right"])
        r = mcq.decimal_square(rng, root=True)
        assert Decimal(r["right"]) ** 2 == Decimal(r["q"].split("√")[1].rstrip("?"))


def test_given_number_and_fields() -> None:
    m = mcq.decimal_square(random.Random(1), given=Decimal("1.2"))
    assert m["q"] == "What is 1.2²?" and m["right"] == "1.44" and m["kind"] == "decimal_square"
    assert m["tries"] == 0 and set(m["why"]) == set(m["options"]) - {"1.44"}


class _Spec:
    def __init__(self, kind: str) -> None:
        self.kind = kind

    def pick(self, level: int, rng: random.Random) -> dict[str, int]:
        return {"n": rng.randint(3, 9)}

    def answer(self, p: dict[str, int]) -> int:
        return p["n"] ** 2

    def wrong(self, p: dict[str, int]) -> dict[str, int | None]:
        return {"double": p["n"] * 2, "none": None}


def test_from_concept() -> None:
    def facts(p: dict[str, int]) -> dict[str, Any]:
        return dict(p)

    def question(p: dict[str, int]) -> str:
        return f"{p['n']}²?"

    notes = {"double": "You doubled {n}."}
    rng = random.Random(2)
    m = mcq.from_concept("sq", _Spec("number"), notes, facts, question, rng, None)
    assert m and m["kind"] == "concept:sq" and len(set(m["options"])) == 4
    n = int(m["q"].rstrip("²?"))
    assert m["right"] == str(n * n) and m["why"][str(n * 2)] == f"You doubled {n}."
    assert m["explain"] == f"The answer is **{n * n}**."
    assert mcq.from_concept("sq", _Spec("point"), notes, facts, question, rng, None) is None
    assert mcq.from_concept("sq", _Spec("number"), notes, facts, lambda p: None, rng, None) is None


def test_pick_option_and_labels() -> None:
    m = {"options": ["2.4", "1.44", "14.4", "1.4"]}
    assert mcq.labels(m) == ["A. 2.4", "B. 1.44", "C. 14.4", "D. 1.4"]
    assert mcq.pick_option(m, "B. 1.44") == "1.44"
    assert mcq.pick_option(m, "c") == "14.4"
    assert mcq.pick_option(m, "it is 1.440") == "1.44"
    assert mcq.pick_option(m, "give me 4 options") is None
    assert mcq.pick_option(m, "99") is None


def test_fmt_and_request_patterns() -> None:
    assert mcq.fmt(Decimal("1.500")) == "1.5" and mcq.fmt(100) == "100" and mcq.fmt(0.25) == "0.25"
    assert mcq.MCQ_REQ.search("give me 4 options") and mcq.DECIMAL.search("square 1.2")
    assert mcq.SQUARE.search("squaring") and mcq.ROOT.search("√5")
    assert mcq.ASK.search("quiz me") and mcq.MANY.search("5 more questions")
