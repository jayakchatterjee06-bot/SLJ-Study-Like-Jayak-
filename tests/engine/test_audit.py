from decimal import Decimal

import pytest

from app.features.engine.audit import audit, safe_eval


def test_real_gpt_run_correct_maths_is_never_flagged() -> None:
    """From the first real GPT-led run (22 Oct): all four engine flags were false alarms on correct maths."""
    real = [
        "Find s: **s = √24 = √(4 × 6) = 2√6**, which is between 4 and 5 (since **4² = 16**, **5² = 25**).",
        "Try x = 3: **3 × 3 × 3 = 27**, so x = 3 is a solution.",
        "Think of multiplication as repeated steps: **3 × 2** means 3 steps of +2: 2 + 2 + 2 = 6.",
        "**3 × (−2)** is 3 steps of −2: −2 + (−2) + (−2) = −6, so **positive × negative = negative**.",
        "0 = (3 + (−3)) × (−2) = 3×(−2) + (−3)×(−2). We know 3×(−2)=−6, so 0 = −6 + (−3)×(−2). Thus (−3)×(−2)=+6.",
        "Now use Pythagoras: distance^2 = **4^2 + 3^2 = 16 + 9 = 25**.",
        "36 × 36 = 1,296 tiles",
        "(s1 - 3 * 11 = 4)",
    ]
    assert audit(real)[1] == []
    assert len(audit(["12² = 140", "3 × 3 × 3 = 9", "1.3 × 1.3 = 1.6."])[1]) == 3


def test_fractions_after_equals_are_not_false_alarms() -> None:
    for s in ("Combine them: 3 ÷ 4 = 3⁄4.", "3 ÷ 4 = 3∕4", "3 ÷ 4 = ¾", "So √(9/16) = 3/4"):
        assert audit([s])[1] == [], s
    assert audit(["3 ÷ 4 = 7"])[1]  # a real slip is still caught


def test_a_wrong_line_gets_a_visible_note() -> None:
    lines, flags = audit(["1 + 4 = 6", "4 × 5 × 9 ÷ 6 = 30"])
    assert flags == ["1 + 4 = 6 should be 5"]
    assert lines == ["1 + 4 = 6  ⚠️ *engine check: 1 + 4 = 6 should be 5*", "4 × 5 × 9 ÷ 6 = 30"]


def test_units_letters_and_percent_are_left_alone() -> None:
    assert audit(["2 + 2 = 5cm", "x2 = 9 + 1", "1 ÷ 2 = 50%", "no sums"])[1] == []


@pytest.mark.parametrize(
    "expr,expected",
    [
        ("1 + 2 * 3", "7"),
        ("7 - 10", "-3"),
        ("1 / 8", "0.125"),
        ("2 ** 4", "16"),
        ("3^2", "9"),
        ("√(16)", "4"),
        ("sqrt(2.25)", "1.5"),
        ("-(3) × +2", "-6"),
        ("9 ÷ 3 − 1", "2"),
        ("0.1 + 0.2", "0.3"),
    ],
)
def test_safe_eval_allowed_operators(expr: str, expected: str) -> None:
    assert safe_eval(expr) == Decimal(expected)


@pytest.mark.parametrize(
    "expr",
    [
        "2 ** 5",
        "2 ** -1",
        "2 ** 0.5",
        "1 / 0",
        "sqrt(-1)",
        "7 % 2",
        "7 // 2",
        "abc",
        "__import__('os')",
        "sqrt(1, 2)",
        "1 +",
        "'a'",
        "True + 1",
        "10 ** 4 * 10 ** 4 * 10",
        "",
    ],
)
def test_safe_eval_refuses_everything_else(expr: str) -> None:
    assert safe_eval(expr) is None
