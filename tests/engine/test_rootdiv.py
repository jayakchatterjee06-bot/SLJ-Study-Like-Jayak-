"""Square root by long division."""

import random
from decimal import Decimal
from typing import Any

from app.features.engine import rootdiv


def _solve(n: Decimal | int) -> dict[str, Any]:
    sol = rootdiv.solve(n)
    assert sol is not None
    return sol


def test_long_division_is_right_for_whole_numbers_and_decimals() -> None:
    rng = random.Random(7)
    for _ in range(1500):
        r = rng.randint(1, 9999)
        s = _solve(r * r)
        assert s["exact"] and int(s["root"]) == r
        assert all(
            row["prod"] == row["divisor"] * row["x"] and row["rem"] == row["cur"] - row["prod"] >= 0
            for row in s["rows"]
        )
    for _ in range(300):
        d = Decimal(rng.randint(1, 999)) / 100
        assert Decimal(_solve(d * d)["root"]) == d
    s = _solve(2)
    assert not s["exact"] and s["root"] == "1.41"
    assert rootdiv.lines(_solve(5476))[2].count("144 × 4 = 576") == 1


def test_out_of_range_and_shown_pairs() -> None:
    assert rootdiv.solve(0) is None and rootdiv.solve(-4) is None
    assert rootdiv.solve(100000000) is None
    s = _solve(576)
    assert s["pairs"] == ["05", "76"] and s["shown"] == ["5", "76"] and s["before"] == 2


def test_lines_end_by_saying_exact_or_not() -> None:
    assert "✓" in rootdiv.lines(_solve(5476))[-1]
    assert "≈ 1.41** (to 2 decimal places)" in rootdiv.lines(_solve(2))[-1]


def test_example_is_exact_and_avoids() -> None:
    rng = random.Random(4)
    for decimal in (False, True):
        for _ in range(50):
            s = rootdiv.example(rng, decimal=decimal)
            assert s["exact"]
            # as in the source, a "decimal" example can draw 2.0 and so have a whole root
            assert ("." in s["root"]) == decimal or (decimal and s["root"] == "2")
    first = rootdiv.example(random.Random(5))
    other = rootdiv.example(random.Random(5), avoid={first["root"]})
    assert other["root"] != first["root"]
    everything = {str(n) for n in range(100)}
    assert rootdiv.example(random.Random(6), avoid=everything)["root"] == "74"
