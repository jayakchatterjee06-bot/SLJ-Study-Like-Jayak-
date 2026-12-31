"""Square root by long division, worked out by the engine one step at a time (the NCERT/ICSE method).
√5476: pair the digits 54|76; 7×7 = 49 ≤ 54, remainder 5; bring down 76 → 576; double the root 7 → 14;
14x × x ≤ 576 gives x = 4 (144 × 4 = 576); remainder 0, so √5476 = 74. Every number here is computed, never guessed.

Ported from Quest Companion v68.3 (backend/app/rootdiv.py).
"""

from __future__ import annotations

import random
from decimal import Decimal
from typing import Any, cast


def _pairs(n: Decimal) -> tuple[list[str], int]:
    """Digits grouped in pairs from the decimal point; returns the pairs and how many are before the point."""
    s = format(n.normalize(), "f")
    whole, _, frac = s.partition(".")
    whole = whole.lstrip("0") or "0"
    if len(whole) % 2:
        whole = "0" + whole
    if len(frac) % 2:
        frac += "0"
    ps = [whole[i : i + 2] for i in range(0, len(whole), 2)] + [
        frac[i : i + 2] for i in range(0, len(frac), 2)
    ]
    return ps, len(whole) // 2


def solve(n: Decimal | int | str, extra_pairs: int = 2) -> dict[str, Any] | None:
    """Square root by the long-division method, step by step (for the board and the picture)."""
    n = Decimal(str(n))
    if n <= 0 or n > Decimal("99999999"):
        return None
    pairs, before = _pairs(n)
    rows: list[dict[str, Any]] = []
    rem, a = 0, 0
    work = list(pairs)
    exact = True
    i = 0
    while i < len(work):
        cur = rem * 100 + int(work[i])
        x = max(d for d in range(10) if (20 * a + d) * d <= cur)
        div = 20 * a + x
        prod = div * x
        rows.append(
            {
                "pair": work[i],
                "cur": cur,
                "double": 2 * a,
                "x": x,
                "divisor": div,
                "prod": prod,
                "rem": cur - prod,
                "root": 10 * a + x,
            }
        )
        rem, a = cur - prod, 10 * a + x
        i += 1
        if (
            i == len(work) and rem and extra_pairs > 0
        ):  # not a perfect square: continue into decimals, then stop
            work.append("00")
            extra_pairs -= 1
            exact = False
    if rem:
        exact = False
    digits = str(a).rjust(len(work), "0")
    root_s = digits[:before].lstrip("0") or "0"
    if len(work) > before:
        root_s += "." + digits[before:]
    root = Decimal(root_s)
    return {
        "n": format(n.normalize(), "f"),
        "pairs": work,
        "shown": [str(int(work[0]))] + work[1:],
        "before": before,
        "rows": rows,
        "root": format(root.normalize(), "f"),
        "exact": exact and root * root == n,
    }


def lines(sol: dict[str, Any]) -> list[str]:
    """The board, one step per line, in the child's words."""
    ps = [str(int(sol["pairs"][0]))] + sol["pairs"][1:]
    shown = " | ".join(ps[: sol["before"]]) + (
        " . " + " | ".join(ps[sol["before"] :]) if len(ps) > sol["before"] else ""
    )
    out = [
        f"**Square root of {sol['n']} by long division.** Pair the digits from the decimal point: **{shown}**"
    ]
    for k, r in enumerate(sol["rows"]):
        if k == 0:
            out.append(
                f"First pair **{r['cur']}**: the biggest square that fits is {r['x']} × {r['x']} = **{r['prod']}**. "
                f"Write **{r['x']}** on top. {r['cur']} − {r['prod']} = **{r['rem']}**."
            )
        else:
            prev = sol["rows"][k - 1]
            out.append(
                f"Bring down the next pair **{r['pair']}**: now we have **{r['cur']}**. Double the root so far: "
                f"{prev['root']} × 2 = **{r['double']}**. Find the digit x with {r['double']}x × x ≤ {r['cur']}: "
                f"**{r['divisor']} × {r['x']} = {r['prod']}**. Write **{r['x']}** on top. {r['cur']} − {r['prod']} = **{r['rem']}**."
            )
    if sol["exact"]:
        out.append(
            f"Remainder **0**, so **√{sol['n']} = {sol['root']}**. Check: {sol['root']} × {sol['root']} = {sol['n']} ✓"
        )
    else:
        out.append(
            f"It doesn't come out exactly, so **√{sol['n']} ≈ {sol['root']}** (to {len(sol['root'].split('.')[1]) if '.' in sol['root'] else 0} decimal places)."
        )
    return out


def example(
    rng: random.Random, avoid: set[str] | None = None, decimal: bool = False
) -> dict[str, Any]:
    for _ in range(50):
        r = Decimal(rng.randint(11, 25)) / 10 if decimal else Decimal(rng.randint(21, 99))
        n = r * r
        if r % 10 == 0:
            continue
        sol = solve(n)
        if sol and sol["exact"] and not ({sol["root"], sol["n"]} & (avoid or set())):
            return sol
    return cast("dict[str, Any]", solve(5476))
