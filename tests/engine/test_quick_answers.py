import random
from typing import Any

import pytest

from app.features.engine import quick_answers as qa


def ctx(secret: str, allowed: bool = False) -> dict[str, Any]:
    return {"facts": {"answer": secret}, "reveal_allowed": allowed}


def test_hide_secret() -> None:
    assert (
        qa.hide_secret("Great try! 12 × 12 = 144 tiles in all.", "144")
        == "Great try! 12 × 12 = ? tiles in all."
    )
    assert qa.hide_secret("2 equal numbers", "2") == "2 equal numbers"  # one digit is not hidden
    assert (
        qa.hide_secret("1444 and 14.4 and -144 and 144.5", "144")
        == "1444 and 14.4 and -144 and 144.5"
    )
    assert qa.hide_secret("so it is 144.", "144") == "so it is ?."
    assert qa.hide_secret("anything 144", None) == "anything 144"


def test_hide_secret_swaps_a_point() -> None:
    out = qa.hide_secret("(3, 5) and (5, 3) are different; (1, 1) stays", "(3, 5)")
    assert out == "(2, 7) and (7, 2) are different; (1, 1) stays"
    assert qa.hide_secret("(2,7)", "(2, 7)") == "(4, 1)"


@pytest.mark.parametrize(
    "question,secret",
    [
        ("what is 12 squared?", "144"),
        ("is 144 a perfect square?", "12"),
        ("root of 144", "12"),
        ("what is 70 + 2?", "72"),
        ("how do I square 35 quickly", "1225"),
        ("what is the cube root of 1728", "12"),
        ("list the squares of 10 to 14", "144"),
        ("how many squares are between 1 and 144", "12"),
        ("1 + 3 + 5 + ... + 23", "144"),
        ("distance between (0, 0) and (5, 12)", "13"),
        ("what is the last digit of 14", "6"),
    ],
)
def test_answer_never_shows_the_childs_secret(question: str, secret: str) -> None:
    out = qa.answer(question, ctx(secret))
    assert out
    if len(secret) > 1:
        assert secret not in out.replace("**", " ").split()
        assert f"**{secret}**" not in out
    else:
        assert "your** problem" in out


@pytest.mark.parametrize(
    "question,expected",
    [
        ("what is 7 squared?", "49"),
        ("is 50 a perfect square?", "isn't a perfect square"),
        ("is 49 a perfect square?", "Yes!"),
        ("root of 81", "**9**"),
        ("root of 50", "between **7** and **8**"),
        ("what is -3 + 5?", "**2**"),
        ("thanks", "welcome"),
        ("I hate maths", "real feeling"),
        ("how do I check my answer", "backwards"),
        ("help with my maths homework", "step by step"),
        ("what is a prime number?", "prime number"),
        ("what is the square root of -9", "**no square root**"),
        ("cube root of 30", "between **3** and **4**"),
        ("what are cube roots", "used three times"),
        ("difference between square and square root", "opposites"),
        ("can a square end in 7", "No, never"),
        ("why is minus times minus positive", "pattern"),
        ("what is 5 divided by zero", "undefined"),
        ("is 0 positive or negative", "Neither"),
        ("distance between (1, 1) and (1, 5)", "vertical"),
        ("distance between (0, 0) and (1, 1)", "1.4"),
        ("why do we write x first", "agreement"),
        ("what is a square number", "times itself"),
        ("can I become a game designer with maths", "coordinates"),
        ("who invented square roots", "4,000"),
        ("tell me a joke", "😄"),
        ("why is it called a square", "square shape"),
        ("what is a quick way to square 100", "10000"),
        ("square of -4", "16"),
    ],
)
def test_answer_common_questions(question: str, expected: str) -> None:
    out = qa.answer(question, None)
    assert out and expected in out


def test_answer_leaves_other_questions_to_the_ai() -> None:
    assert qa.answer("tell me about volcanoes", None) is None
    assert qa.answer("", None) is None
    assert (
        qa.answer("what is 12 squared?", ctx("144", allowed=True))
        == "12 squared = 12 × 12 = **144**."
    )


def test_method_lists_and_counts() -> None:
    md = qa.method("list all squares till 100", None)
    assert md and md["shape"] == "sq_count" and "**10** of them" in md["say"]
    md = qa.method("list squares below 100", ctx("49"))
    assert md and "**?** (yours to find!)" in md["lines"][0]
    md = qa.method("show the squares of 1 to 5", None)
    assert md and md["shape"] == "sq_area"
    md = qa.method("how many squares are there between 10 and 50", None)
    assert md and md["params"] == {"a": 10, "b": 50} and "**4**" in md["say"]
    md = qa.method("list squares from 5 to 8", None)
    assert md and md["lines"] == [] and "no square numbers" in md["say"]
    md = qa.method("last digit of 47 squared", None)
    assert md and md["params"] == {"n": 47} and "**9**" in md["say"]
    md = qa.method("1 + 3 + 5 + ... + 19", None)
    assert md and md["shape"] == "sq_oddsum" and "**100**" in md["say"]
    md = qa.method("root of 2.25", None)
    assert md and md["shape"] is None and md["lines"]
    assert qa.method("hello", None) is None


def test_decimal_root() -> None:
    res = qa.decimal_root("root of 2.25", None)
    assert res and "**1.5**" in res[1][3]
    res = qa.decimal_root("root of .9", None)
    assert res and "isn't a perfect square" in res[0] and res[1] == []
    res = qa.decimal_root("How do I find the square root of a decimal?", None)
    assert res and "2.25" in res[0] and len(res[1]) == 5
    res = qa.decimal_root("root of 2.25", ctx("15"))
    assert res and "1.44" in res[0] and "15" not in " ".join(res[1])
    assert qa.decimal_root("root of 81", None) is None
    assert qa.decimal_root("add 1.5", None) is None


def test_practice_question() -> None:
    q = qa.practice_question("square root of a decimal", rng=random.Random(3))
    assert q and q["answer"] in [root for _square, root in qa.DEC_PRACTICE]
    first = qa.practice_question("root of 2.25", shown="1.69", secret="1.1")
    assert first and first["answer"] == "0.8"
    assert qa.practice_question("what is 3 + 4") is None


def test_beyond_uses_the_safe_callback() -> None:
    def safe(result: Any, line: str) -> str:
        return f"{result}|{line}"

    out = qa.beyond("cube root of 27", None, safe)
    assert out and out.startswith("3|")
    assert qa.beyond("hello", None, safe) is None
