"""v54 trap-focused questions: numbers chosen ON PURPOSE so a common mistake gives a believable wrong answer.

If the child falls in, the guide names the exact step that went wrong (the known mistake) and they try again; if they
dodge it, they hear which trap they dodged. Nothing is announced before they answer.

Ported from Quest Companion v68.3 (backend/app/traps.py).
"""

from __future__ import annotations

import random
from collections.abc import Callable
from typing import Any

from app.features.engine.concepts import DIAGNOSE, SPECS

# what makes the trap really tempting for this kind of question (on top of: every known mistake gives its own wrong value)
TEMPTING: dict[str, Callable[[dict[str, Any]], bool]] = {
    "sq_area": lambda p: p["n"] >= 4,
    "sq_units": lambda p: (
        (p["n"] % 10) ** 2 >= 10
    ),  # the digit's square has two digits: copy/double fail
    "int_add": lambda p: p["a"] < 0 < p["a"] + p["b"],  # crosses zero
    "int_sub": lambda p: p["a"] - p["b"] < 0,
    "int_mul": lambda p: p["a"] < 0,
    "int_diff": lambda p: p["a"] < 0 < p["b"],
    "sq_root": lambda p: p["N"] % 2 == 0,  # halving gives a whole number
    "co_read": lambda p: p["x"] * p["y"] < 0 and abs(p["x"]) != abs(p["y"]),
    "co_plot": lambda p: p["x"] * p["y"] < 0 and abs(p["x"]) != abs(p["y"]),
    "co_mid": lambda p: (p["x1"] + p["x2"]) != 0 and (p["y1"] + p["y2"]) != 0,
    "sq_grow": lambda p: True,
    "int_missing": lambda p: True,
    "int_order": lambda p: True,
    "int_div": lambda p: True,
    "int_pattern": lambda p: True,
    "co_quadrant": lambda p: True,
    "co_reflect": lambda p: True,
    "co_translate": lambda p: True,
    "sq_oddsum": lambda p: True,
    "sq_count": lambda p: p["a"] > 1,
}

# the mistake in everyday words ("…because they ___")
SAY = {
    ("sq_area", "doubled"): "double the side instead of squaring it",
    ("sq_area", "perimeter"): "count only the tiles around the edge",
    ("sq_units", "copied_digit"): "keep the last digit the same",
    ("sq_units", "doubled"): "double the last digit",
    ("int_add", "added_sizes"): "add the sizes and forget the minus",
    ("int_add", "sign_flip"): "keep the minus sign at the end",
    ("int_sub", "no_sign"): "do bigger minus smaller",
    ("int_sub", "added"): "add instead of taking away",
    ("int_mul", "sign_flip"): "forget that negative × positive is negative",
    ("int_mul", "added"): "add instead of multiplying",
    ("int_diff", "subtracted_sizes"): "subtract the sizes instead of adding both sides of zero",
    ("sq_root", "halved"): "halve the number instead of finding its square root",
    ("co_read", "swapped"): "read y before x",
    ("co_read", "sign_x"): "forget that left is negative",
    ("co_plot", "swapped"): "move up first instead of across",
    ("co_mid", "not_halved"): "add the coordinates but forget to halve",
    ("sq_grow", "no_corner"): "forget the corner tile",
    ("sq_grow", "total"): "count the whole new square",
}


def has(cid: str) -> bool:
    return cid in TEMPTING


def ok(cid: str, p: dict[str, Any]) -> bool:
    spec = SPECS[cid]
    ans = spec.answer(p)
    wrong = [v for v in spec.wrong(p).values() if v != -999]
    mine = [m for m in DIAGNOSE.get(cid, {}) if spec.wrong(p).get(m) not in (None, -999)]
    return (
        bool(mine)
        and all(v != ans for v in wrong)
        and len(set(map(str, wrong))) == len(wrong)
        and TEMPTING[cid](p)
    )


def pick(
    cid: str, spice: int, rng: random.Random, avoid: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    spec = SPECS[cid]
    for _ in range(80):
        p = spec.pick(spice, rng)
        if p != avoid and ok(cid, p):
            return p
    return None


def mistakes(cid: str, p: dict[str, Any]) -> list[str]:
    return [m for m in DIAGNOSE.get(cid, {}) if SPECS[cid].wrong(p).get(m) not in (None, -999)]


def said(cid: str, mis: str) -> str:
    return SAY.get((cid, mis)) or f"mix up {DIAGNOSE.get(cid, {}).get(mis, 'one step')}"
