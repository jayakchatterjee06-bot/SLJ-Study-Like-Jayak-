"""Hand-checked question bank for the concept check: claims that surprise children (always / sometimes / never,
true / false), questions that make them invent their own example, and comparisons.

Every claim carries the evidence the engine re-checks at load time ("checks"): arithmetic comparisons such as
"(-2)*(-3) > 0", or a named verifier ("last_digits"). A claim whose evidence fails is dropped, never shown.
More items can be authored with GPT at build time (tools/build_bank.py); they land in data/bank_extra.json and go
through exactly the same checks.

Ported from Quest Companion v68.3 (backend/app/bank.py)."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.features.engine.audit import safe_eval

ASN = ["Always true", "Sometimes true", "Never true"]
TF = ["True", "False"]


def _sq(n: int) -> bool:
    return n >= 0 and math.isqrt(n) ** 2 == n


VERIFY: dict[str, Callable[[], bool]] = {  # named facts that need more than one sum to show
    "last_digits": lambda: {n * n % 10 for n in range(10)} == {0, 1, 4, 5, 6, 9},
    "even_squares": lambda: all((n * n) % 2 == 0 for n in range(0, 200, 2)),
    "odd_factors": lambda: all(
        (sum(1 for d in range(1, n + 1) if n % d == 0) % 2 == 1) == _sq(n) for n in range(1, 200)
    ),
    "squares_10_30": lambda: [n for n in range(10, 31) if _sq(n)] == [16, 25],
    "sum_of_squares_sometimes": lambda: _sq(9 + 16) and not _sq(1 + 4),
    "quadrant_III": lambda: -3 < 0 and -4 < 0,
    "squares_double": lambda: 2 * 2 == 2 + 2 and 5 * 5 != 2 * 5,
}

# (grade, kind, claim, answer, checks, why, idea, picture)
COUNTER: list[dict[str, Any]] = [
    # ---------- Class 7: integers ----------
    {
        "g": 7,
        "kind": "asn",
        "claim": "Adding a number makes the answer bigger.",
        "answer": "Sometimes true",
        "checks": ["5 + 3 > 5", "5 + (-3) < 5"],
        "idea": "int_add",
        "why": "Adding a **positive** number moves you right (bigger): 5 + 3 = 8. Adding a **negative** number moves you left (smaller): 5 + (−3) = 2.",
        "pic": {"type": "number_line", "params": {"concept": "int_points", "pts": [2, 5, 8]}},
    },
    {
        "g": 7,
        "kind": "asn",
        "claim": "Taking away a negative number makes the answer smaller.",
        "answer": "Never true",
        "checks": ["5 - (-2) > 5", "-4 - (-1) > -4"],
        "idea": "int_sub",
        "why": "Taking away a negative is the same as adding: 5 − (−2) = 5 + 2 = 7. It always makes the answer **bigger**.",
        "pic": {"type": "number_line", "params": {"concept": "int_points", "pts": [5, 7]}},
    },
    {
        "g": 7,
        "kind": "tf",
        "claim": "−8 is bigger than −3.",
        "answer": "False",
        "checks": ["-8 < -3"],
        "idea": "int_order",
        "why": "On the number line −8 is further **left** than −3, so it is smaller. Think of temperatures: −8 °C is colder than −3 °C.",
        "pic": {"type": "number_line", "params": {"concept": "int_points", "pts": [-8, -3]}},
    },
    {
        "g": 7,
        "kind": "asn",
        "claim": "A negative number times a negative number is negative.",
        "answer": "Never true",
        "checks": ["(-2)*(-3) > 0", "(-5)*(-1) > 0"],
        "idea": "int_mul",
        "why": "Negative × negative is **positive**: (−2) × (−3) = 6. Each negative turns the direction round, and two turns face you forward again.",
    },
    {
        "g": 7,
        "kind": "asn",
        "claim": "Two negative numbers add up to a negative number.",
        "answer": "Always true",
        "checks": ["(-2)+(-3) < 0", "(-10)+(-1) < 0"],
        "idea": "int_add",
        "why": "Both moves go left from 0, so you can never get back to the positive side: (−2) + (−3) = −5.",
        "pic": {"type": "number_line", "params": {"concept": "int_points", "pts": [0, -2, -5]}},
    },
    {
        "g": 7,
        "kind": "asn",
        "claim": "Multiplying by a number makes the answer bigger.",
        "answer": "Sometimes true",
        "checks": ["3*2 > 3", "3*(-2) < 3", "3*0 < 3"],
        "idea": "int_mul",
        "why": "3 × 2 = 6 is bigger, but 3 × (−2) = −6 and 3 × 0 = 0 are smaller.",
    },
    {
        "g": 7,
        "kind": "tf",
        "claim": "0 is neither positive nor negative.",
        "answer": "True",
        "checks": ["0 == 0"],
        "idea": "int_order",
        "why": "0 is the meeting point of the number line: positives are to its right, negatives to its left, and 0 is neither.",
    },
    {
        "g": 7,
        "kind": "asn",
        "claim": "A negative number divided by a negative number is negative.",
        "answer": "Never true",
        "checks": ["(-12)/(-3) > 0"],
        "idea": "int_div",
        "why": "The sign rule for dividing is the same as for multiplying: (−12) ÷ (−3) = 4, positive.",
    },
    {
        "g": 7,
        "kind": "tf",
        "claim": "−1 is the biggest negative integer.",
        "answer": "True",
        "checks": ["-1 > -2"],
        "idea": "int_order",
        "why": "−1 is the negative integer closest to 0, so it is the biggest one: −1 > −2 > −3 …",
    },
    {
        "g": 7,
        "kind": "asn",
        "claim": "The gap between a positive and a negative number is bigger than both numbers.",
        "answer": "Always true",
        "checks": ["3 - (-2) > 3", "1 - (-1) > 1"],
        "idea": "int_diff",
        "why": "To get from a negative to a positive you cross 0, so the gap is both sizes added: from −2 to 3 is 2 + 3 = 5 steps.",
        "pic": {"type": "number_line", "params": {"concept": "int_points", "pts": [-2, 0, 3]}},
    },
    {
        "g": 7,
        "kind": "tf",
        "claim": "(−3) + 5 and 5 + (−3) give the same answer.",
        "answer": "True",
        "checks": ["-3 + 5 == 5 + (-3)"],
        "idea": "int_add",
        "why": "Adding works in any order: both are 2. Start at −3 and go up 5, or start at 5 and go down 3.",
    },
    # ---------- Class 8: squares and square roots ----------
    {
        "g": 8,
        "kind": "asn",
        "claim": "Squaring a number makes it bigger.",
        "answer": "Sometimes true",
        "checks": ["3**2 > 3", "1**2 == 1", "0.5**2 < 0.5"],
        "idea": "sq_area",
        "why": "3² = 9 is bigger, but 1² = 1 stays the same and 0.5² = 0.25 is **smaller**: half of a half is a quarter.",
    },
    {
        "g": 8,
        "kind": "tf",
        "claim": "A square number can end in 7.",
        "answer": "False",
        "checks": ["@last_digits"],
        "idea": "sq_units",
        "why": "The last digit of a square depends only on the last digit of the number. 0²…9² end in 0, 1, 4, 9, 6, 5, 6, 9, 4, 1: never 2, 3, 7 or 8.",
    },
    {
        "g": 8,
        "kind": "tf",
        "claim": "√(9 + 16) = √9 + √16",
        "answer": "False",
        "checks": ["sqrt(9+16) == 5", "sqrt(9) + sqrt(16) == 7"],
        "idea": "sq_root",
        "why": "√(9 + 16) = √25 = **5**, but √9 + √16 = 3 + 4 = **7**. Square roots don't split over adding.",
    },
    {
        "g": 8,
        "kind": "asn",
        "claim": "The square of an even number is even.",
        "answer": "Always true",
        "checks": ["@even_squares", "4**2 == 16"],
        "idea": "sq_area",
        "why": "An even number is 2 × something, so its square is 4 × something × something: always even.",
    },
    {
        "g": 8,
        "kind": "asn",
        "claim": "A perfect square has an odd number of factors.",
        "answer": "Always true",
        "checks": ["@odd_factors"],
        "idea": "sq_perfect",
        "why": "Factors come in pairs (2 × 18 = 36), except the square root, which pairs with itself (6 × 6). That one makes the count odd. It's the locker puzzle!",
    },
    {
        "g": 8,
        "kind": "tf",
        "claim": "1 + 3 + 5 + 7 = 4²",
        "answer": "True",
        "checks": ["1+3+5+7 == 4**2"],
        "idea": "sq_oddsum",
        "why": "The first 4 odd numbers make a 4 by 4 square: each odd number is one more L-shaped ring.",
        "pic": {"type": "square_tiles", "params": {"concept": "sq_oddsum", "k": 4, "last": 7}},
    },
    {
        "g": 8,
        "kind": "asn",
        "claim": "Squaring a number is the same as doubling it.",
        "answer": "Sometimes true",
        "checks": ["@squares_double"],
        "idea": "sq_area",
        "why": "Only for 2 (and 0): 2 × 2 = 2 + 2. For 5, squaring gives 25 but doubling gives 10.",
    },
    {
        "g": 8,
        "kind": "tf",
        "claim": "There are exactly 2 perfect squares between 10 and 30.",
        "answer": "True",
        "checks": ["@squares_10_30"],
        "idea": "sq_count",
        "why": "16 = 4² and 25 = 5². 9 is too small and 36 too big.",
    },
    {
        "g": 8,
        "kind": "asn",
        "claim": "Two square numbers add up to a square number.",
        "answer": "Sometimes true",
        "checks": ["@sum_of_squares_sometimes"],
        "idea": "sq_perfect",
        "why": "9 + 16 = 25 = 5² works, but 1 + 4 = 5 is not a square.",
    },
    {
        "g": 8,
        "kind": "tf",
        "claim": "(−4)² = −16",
        "answer": "False",
        "checks": ["(-4)**2 == 16"],
        "idea": "sq_area",
        "why": "(−4)² = (−4) × (−4) = **16**: negative × negative is positive.",
    },
    # ---------- Class 9: coordinates ----------
    {
        "g": 9,
        "kind": "tf",
        "claim": "(3, −2) and (−2, 3) are the same point.",
        "answer": "False",
        "checks": ["3 != -2"],
        "idea": "co_read",
        "why": "Order matters: across first, then up or down. (3, −2) is 3 right and 2 down; (−2, 3) is 2 left and 3 up.",
        "pic": {"type": "coord_grid", "params": {"concept": "co_read", "x": 3, "y": -2}},
    },
    {
        "g": 9,
        "kind": "asn",
        "claim": "A point on the x-axis has y = 0.",
        "answer": "Always true",
        "checks": ["0 == 0"],
        "idea": "co_read",
        "why": "The x-axis is the line where you haven't moved up or down at all, so y is 0 everywhere on it: (5, 0), (−2, 0)…",
    },
    {
        "g": 9,
        "kind": "tf",
        "claim": "The point (−3, −4) is in quadrant II.",
        "answer": "False",
        "checks": ["@quadrant_III"],
        "idea": "co_quadrant",
        "why": "Both numbers are negative (left and down), so it is in quadrant **III**. Quadrant II is left and up (−, +).",
        "pic": {"type": "coord_grid", "params": {"concept": "co_read", "x": -3, "y": -4}},
    },
    {
        "g": 9,
        "kind": "tf",
        "claim": "The distance from (−3, 0) to (4, 0) is 1.",
        "answer": "False",
        "checks": ["4 - (-3) == 7"],
        "idea": "co_dist",
        "why": "You cross 0: 3 steps from −3 to 0, then 4 more to 4. The distance is **7**, not 4 − 3.",
    },
    {
        "g": 9,
        "kind": "tf",
        "claim": "Reflecting (2, 5) in the x-axis gives (−2, 5).",
        "answer": "False",
        "checks": ["-5 == -(5)"],
        "idea": "co_reflect",
        "why": "A mirror on the x-axis flips up and down, so y changes sign: (2, **−5**). x stays the same.",
    },
    {
        "g": 9,
        "kind": "asn",
        "claim": "Moving a point to the right changes its y-coordinate.",
        "answer": "Never true",
        "checks": ["0 == 0"],
        "idea": "co_translate",
        "why": "Right and left change only x. Up and down change only y.",
    },
    {
        "g": 9,
        "kind": "asn",
        "claim": "A point with a negative x-coordinate is to the left of the y-axis.",
        "answer": "Always true",
        "checks": ["-1 < 0"],
        "idea": "co_read",
        "why": "Negative x means you moved left from the origin, so you're on the left of the y-axis.",
    },
    {
        "g": 9,
        "kind": "tf",
        "claim": "The midpoint of (−4, 2) and (4, 6) is (0, 4).",
        "answer": "True",
        "checks": ["(-4+4)/2 == 0", "(2+6)/2 == 4"],
        "idea": "co_mid",
        "why": "Add and halve each: (−4 + 4) ÷ 2 = 0 and (2 + 6) ÷ 2 = 4, so (0, 4).",
    },
    {
        "g": 9,
        "kind": "tf",
        "claim": "The origin is the point (0, 0).",
        "answer": "True",
        "checks": ["0 == 0"],
        "idea": "co_read",
        "why": "The origin is where the two axes cross: no steps across, no steps up.",
    },
    # ---------- v60: a bigger bank, including the new kinds ----------
    {
        "g": 7,
        "kind": "asn",
        "claim": "Multiplying by a negative number makes the answer smaller.",
        "answer": "Sometimes true",
        "checks": ["4*(-2) < 4", "(-4)*(-2) > -4"],
        "idea": "int_mul",
        "why": "4 × (−2) = −8 is smaller than 4, but (−4) × (−2) = 8 is bigger than −4. It depends on the sign you start with.",
    },
    {
        "g": 7,
        "kind": "tf",
        "claim": "In 20 + (−3) × 4, you add first.",
        "answer": "False",
        "checks": ["20 + (-3)*4 == 8"],
        "idea": "int_bodmas",
        "why": "Multiply first: (−3) × 4 = −12, then 20 + (−12) = **8**. Adding first would give 68, which is wrong.",
    },
    {
        "g": 7,
        "kind": "asn",
        "claim": "The product of two negative numbers is negative.",
        "answer": "Never true",
        "checks": ["(-2)*(-3) > 0", "(-7)*(-1) > 0"],
        "idea": "int_mul",
        "why": "Two negatives always make a positive: (−2) × (−3) = 6.",
    },
    {
        "g": 7,
        "kind": "asn",
        "claim": "Subtracting a number makes the answer smaller.",
        "answer": "Sometimes true",
        "checks": ["5 - 2 < 5", "5 - (-2) > 5"],
        "idea": "int_sub",
        "why": "5 − 2 = 3 is smaller, but 5 − (−2) = 7 is bigger.",
    },
    {
        "g": 7,
        "kind": "tf",
        "claim": "−1 is the biggest negative whole number.",
        "answer": "True",
        "checks": ["-1 > -2", "-1 < 0"],
        "idea": "int_order",
        "why": "On the number line −1 is closest to zero, so it's bigger than −2, −3, −4…",
    },
    {
        "g": 7,
        "kind": "asn",
        "claim": "Dividing a negative number by a negative number gives a positive answer.",
        "answer": "Always true",
        "checks": ["(-12)/(-3) > 0", "(-5)/(-5) > 0"],
        "idea": "int_div",
        "why": "Same signs → positive: (−12) ÷ (−3) = 4.",
    },
    {
        "g": 8,
        "kind": "tf",
        "claim": "35² = 1225.",
        "answer": "True",
        "checks": ["35**2 == 1225"],
        "idea": "sq_end5",
        "why": "3 × 4 = 12, then write 25: **1225**. Every number ending in 5 squares to something ending in 25.",
    },
    {
        "g": 8,
        "kind": "asn",
        "claim": "The square of a number ending in 5 ends in 25.",
        "answer": "Always true",
        "checks": ["15**2 == 225", "85**2 == 7225", "105**2 == 11025"],
        "idea": "sq_end5",
        "why": "(10t + 5)² = 100·t(t + 1) + 25, so the last two digits are always 25.",
    },
    {
        "g": 8,
        "kind": "tf",
        "claim": "300² = 9000.",
        "answer": "False",
        "checks": ["300**2 == 90000"],
        "idea": "sq_zeros",
        "why": "300 × 300 = 9 followed by **four** zeros: 90 000. Each 300 brings two zeros.",
    },
    {
        "g": 8,
        "kind": "tf",
        "claim": "(20 + 3)² = 20² + 3².",
        "answer": "False",
        "checks": ["(20+3)**2 == 529", "20**2 + 3**2 == 409"],
        "idea": "sq_identity",
        "why": "(20 + 3)² = 400 + 2 × 20 × 3 + 9 = **529**. Just 400 + 9 = 409 misses the two middle pieces.",
    },
    {
        "g": 8,
        "kind": "tf",
        "claim": "√50 is between 7 and 8.",
        "answer": "True",
        "checks": ["49 < 50", "50 < 64"],
        "idea": "sq_estimate",
        "why": "7² = 49 and 8² = 64, and 50 is between them, so √50 is between 7 and 8 (about 7.07).",
    },
    {
        "g": 8,
        "kind": "asn",
        "claim": "A perfect square has an even number of factors.",
        "answer": "Never true",
        "checks": ["@odd_factors"],
        "idea": "sq_perfect",
        "why": "Factors come in pairs, except the root of a square pairs with itself: 36 has 1, 2, 3, 4, **6**, 9, 12, 18, 36: nine factors, an odd number.",
    },
    {
        "g": 8,
        "kind": "asn",
        "claim": "The square root of a number is smaller than the number.",
        "answer": "Sometimes true",
        "checks": ["3*3 == 9", "3 < 9", "0.5*0.5 == 0.25", "0.5 > 0.25"],
        "idea": "sq_root",
        "why": "√9 = 3 is smaller than 9, but √0.25 = 0.5 is bigger than 0.25 (and √1 = 1).",
    },
    {
        "g": 9,
        "kind": "tf",
        "claim": "A rectangle from (−2, 1) to (3, 4) has area 15.",
        "answer": "True",
        "checks": ["(3-(-2))*(4-1) == 15"],
        "idea": "co_area",
        "why": "Width 3 − (−2) = 5, height 4 − 1 = 3, area 5 × 3 = **15**.",
    },
    {
        "g": 9,
        "kind": "asn",
        "claim": "A point with a negative x-coordinate is left of the y-axis.",
        "answer": "Always true",
        "checks": ["-1 < 0"],
        "idea": "co_read",
        "why": "x < 0 means left of the y-axis, whatever y is.",
    },
    {
        "g": 9,
        "kind": "tf",
        "claim": "The midpoint of (0, 0) and (6, 4) is (3, 2).",
        "answer": "True",
        "checks": ["(0+6)/2 == 3", "(0+4)/2 == 2"],
        "idea": "co_mid",
        "why": "Average the x's: (0 + 6) ÷ 2 = 3; average the y's: (0 + 4) ÷ 2 = 2.",
    },
    {
        "g": 9,
        "kind": "asn",
        "claim": "Reflecting a point in the x-axis changes its x-coordinate.",
        "answer": "Never true",
        "checks": ["3 == 3"],
        "idea": "co_reflect",
        "why": "The x-axis is the mirror, so x stays and **y changes sign**: (3, 2) → (3, −2).",
    },
    {
        "g": 9,
        "kind": "tf",
        "claim": "(0, 5) lies on the y-axis.",
        "answer": "True",
        "checks": ["0 == 0"],
        "idea": "co_quadrant",
        "why": "x = 0 means no steps left or right, so the point is on the y-axis (in no quadrant).",
    },
]

CMP = re.compile(r"^(.+?)\s*(==|!=|<=|>=|<|>)\s*(.+)$")


def holds(check: str) -> bool:
    """One piece of evidence: '(-2)*(-3) > 0' or '@last_digits'."""
    check = check.strip()
    if check.startswith("@"):
        f = VERIFY.get(check[1:])
        return bool(f and f())
    m = CMP.match(check)
    if not m:
        return False
    a, op, b = safe_eval(m.group(1)), m.group(2), safe_eval(m.group(3))
    if a is None or b is None:
        return False
    return {"==": a == b, "!=": a != b, "<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]


def _valid(item: dict[str, Any]) -> bool:
    opts = ASN if item.get("kind") == "asn" else TF if item.get("kind") == "tf" else None
    return bool(
        opts
        and item.get("answer") in opts
        and item.get("claim")
        and item.get("why")
        and item.get("checks")
        and all(holds(c) for c in item["checks"])
        and item.get("g") in (7, 8, 9)
    )


EXTRA = Path(__file__).resolve().parent / "data" / "bank_extra.json"


def load() -> list[dict[str, Any]]:
    """The built-in claims plus any authored at build time, each one re-checked. Invalid ones are dropped."""
    items = [x for x in COUNTER if _valid(x)]
    try:
        extra = json.loads(EXTRA.read_text(encoding="utf-8")) if EXTRA.exists() else []
    except Exception:  # noqa: BLE001
        extra = []
    seen = {x["claim"].lower() for x in items}
    for x in extra if isinstance(extra, list) else []:
        if isinstance(x, dict) and _valid(x) and x["claim"].lower() not in seen:
            items.append({**x, "authored": True})
            seen.add(x["claim"].lower())
    return items


BANK = load()


def dec(v: Any) -> str:
    """A Decimal as a child would write it (5, 0.25, −3)."""
    if isinstance(v, Decimal):
        v = int(v) if v == int(v) else float(v)
    return str(v).replace("-", "−")
