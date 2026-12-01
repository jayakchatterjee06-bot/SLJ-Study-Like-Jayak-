import math
import random
from decimal import Decimal

import pytest

from app.features.interactive_models.long_division import InvalidNumber, long_division


@pytest.mark.parametrize(
    "number, root, remainder",
    [("529", "23", 0), ("4096", "64", 0), ("12.96", "3.6", 0), ("7000", "83", 111),
     ("15.21", "3.9", 0), ("0.0169", "0.13", 0), ("1", "1", 0), ("100", "10", 0), ("5", "2", 1)],
)  # fmt: skip
def test_known_roots(number: str, root: str, remainder: int) -> None:
    result = long_division(number)
    assert result.root == root and result.remainder == remainder
    assert result.exact == (remainder == 0)


def test_every_whole_number_matches_exact_integer_roots() -> None:
    rng = random.Random(7)
    for _ in range(1500):
        k = rng.randint(1, 10 ** rng.randint(1, 11))
        result = long_division(str(k))
        assert result.root == str(math.isqrt(k))
        assert result.remainder == k - math.isqrt(k) ** 2


def test_decimals_match_exact_roots() -> None:
    rng = random.Random(11)
    for _ in range(800):
        places = rng.randint(1, 4)
        text = f"{rng.randint(0, 10**5)}.{str(rng.randint(0, 10**places - 1)).zfill(places)}"
        padded = places + places % 2
        scaled = int(text.replace(".", "")) * (10 ** (places % 2))
        assert Decimal(long_division(text).root) == Decimal(math.isqrt(scaled)) / 10 ** (
            padded // 2
        )


def test_steps_explain_each_pair_and_end_with_the_answer() -> None:
    steps = long_division("529").steps
    assert "5 | 29" in steps[0].text
    assert "43 × 3 = 129" in steps[3].text
    assert steps[-1].text.endswith("√529 = 23.") and steps[-1].quotient == "23"


def test_not_a_perfect_square_says_what_the_remainder_means() -> None:
    last = long_division("7000").steps[-1].text
    assert "not a perfect square" in last and "111" in last


def test_extra_pairs_continue_after_the_decimal_point() -> None:
    assert long_division("2", extra_pairs=2).root == "1.41"


@pytest.mark.parametrize("bad", ["", "abc", "-4", "1e5", "12.34567", "1" * 13, "4.", ".5"])
def test_bad_input_is_rejected(bad: str) -> None:
    with pytest.raises(InvalidNumber):
        long_division(bad)
