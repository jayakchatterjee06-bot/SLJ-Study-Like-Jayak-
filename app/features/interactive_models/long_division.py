"""Square root by the long-division method, as a list of teaching steps.

The numbers come from exact integer arithmetic, so the steps the learner sees are always
true. The browser only draws them.
"""

import math
import re
from dataclasses import dataclass

MAX_DIGITS = 12
MAX_DECIMALS = 4
MAX_EXTRA_PAIRS = 2
_PATTERN = re.compile(rf"^\d{{1,{MAX_DIGITS}}}(\.\d{{1,{MAX_DECIMALS}}})?$")


class InvalidNumber(ValueError):
    pass


@dataclass(frozen=True)
class Step:
    text: str
    quotient: str  # the root digits found so far, with the decimal point in place
    remainder: int | None = None


@dataclass(frozen=True)
class Result:
    number: str
    pairs: list[str]
    steps: list[Step]
    root: str
    remainder: int
    exact: bool


def _groups(number: str, extra_pairs: int) -> tuple[list[str], int]:
    """Pairs of digits, grouped outwards from the decimal point. Also returns pairs before it."""
    whole, _, frac = number.partition(".")
    whole = whole.lstrip("0") or "0"
    if len(whole) % 2:
        whole = "0" + whole
    if len(frac) % 2:
        frac += "0"
    frac += "00" * extra_pairs
    pairs = [whole[i : i + 2] for i in range(0, len(whole), 2)]
    pairs += [frac[i : i + 2] for i in range(0, len(frac), 2)]
    return pairs, len(whole) // 2


def _with_point(digits: list[int], before_point: int) -> str:
    text = "".join(str(d) for d in digits)
    if len(digits) <= before_point:
        return text.lstrip("0") or "0"
    whole = text[:before_point].lstrip("0") or "0"
    return f"{whole}.{text[before_point:]}"


def long_division(number: str, extra_pairs: int = 0) -> Result:
    if not _PATTERN.match(number) or not 0 <= extra_pairs <= MAX_EXTRA_PAIRS:
        raise InvalidNumber("give a number with up to 12 digits and at most 4 decimal places")
    groups, before_point = _groups(number, extra_pairs)
    shown = [groups[0].lstrip("0") or "0", *groups[1:]]
    steps = [
        Step(
            "Put a bar over every pair of digits, starting at the decimal point (or the units "
            f"digit) and moving outwards: {' | '.join(shown)}.",
            "",
        )
    ]
    digits: list[int] = []
    remainder = 0
    for index, group in enumerate(groups):
        current = remainder * 100 + int(group)
        root_so_far = int("".join(str(d) for d in digits) or "0")
        if index == 0:
            digit = math.isqrt(current)
            product = digit * digit
            steps.append(
                Step(
                    f"Take the first pair, {shown[0]}. The biggest square that is not more than "
                    f"{current} is {product} = {digit} × {digit}, so the first digit of the "
                    f"root is {digit}.",
                    "",
                )
            )
        else:
            double = 2 * root_so_far
            digit = max(d for d in range(10) if (double * 10 + d) * d <= current)
            product = (double * 10 + digit) * digit
            steps.append(
                Step(
                    f"Bring down the next pair, {group}: the number is now {current}. Double the "
                    f"root so far ({root_so_far}) to get {double}. Find the largest digit d with "
                    f"{double}d × d not more than {current}: d = {digit}, because "
                    f"{double * 10 + digit} × {digit} = {product}.",
                    "",
                )
            )
        remainder = current - product
        digits.append(digit)
        steps.append(
            Step(
                f"Subtract: {current} − {product} = {remainder}.",
                _with_point(digits, before_point),
                remainder,
            )
        )
    root = _with_point(digits, before_point)
    exact = remainder == 0
    if exact:
        final = f"The remainder is 0 and no pairs are left, so √{number} = {root}."
    elif extra_pairs or "." in number:
        final = (
            f"The remainder is {remainder}, so {number} is not an exact square. "
            f"The root so far is {root}."
        )
    else:
        final = (
            f"The remainder is {remainder}, not 0, so {number} is not a perfect square. The whole "
            f"part of the root is {root}, and {remainder} is how much you subtract from {number} "
            "to reach the perfect square just below it."
        )
    steps.append(Step(final, root, remainder))
    return Result(number, shown, steps, root, remainder, exact)
