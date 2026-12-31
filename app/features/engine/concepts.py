"""The maths behind each concept: how numbers are picked (inside teacher-set
ranges), the correct answer, common wrong answers, and the facts hints may use.
All computed in Python. The AI only ever writes words around these numbers.

Ported from Quest Companion v68.3 (backend/app/concepts.py).
"""

from __future__ import annotations

import contextvars
import math as _m
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.features.engine.composer import engine_compose, pretty

Num = int
Point = tuple[int, int]


@dataclass
class Spec:
    kind: str  # number | point | plot
    pick: Callable[[int, random.Random], dict[str, Any]]
    answer: Callable[[dict[str, Any]], Any]
    story_numbers: Callable[[dict[str, Any]], list[int]]  # numbers the story must contain
    wrong: Callable[
        [dict[str, Any]], dict[str, Any]
    ]  # misconception id -> the wrong value it produces
    facts: Callable[[dict[str, Any]], dict[str, Any]]


def _r(spice: int, ranges: dict[int, tuple[int, int]], rng: random.Random) -> int:
    lo, hi = ranges[max(1, min(3, spice))]
    return rng.randint(lo, hi)


# ---------------- Class 7: integers ----------------
def _int_add_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    a = -_r(sp, {1: (2, 5), 2: (3, 9), 3: (6, 15)}, rng)
    b = _r(sp, {1: (6, 9), 2: (10, 15), 3: (16, 25)}, rng)
    return {"a": a, "b": b}


def _int_sub_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    a = _r(sp, {1: (1, 3), 2: (2, 6), 3: (4, 9)}, rng)
    b = a + _r(sp, {1: (1, 3), 2: (2, 5), 3: (3, 8)}, rng)
    return {"a": a, "b": b}


def _int_diff_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    a = -_r(sp, {1: (1, 4), 2: (3, 8), 3: (6, 12)}, rng)
    b = _r(sp, {1: (5, 12), 2: (12, 25), 3: (22, 35)}, rng)
    return {"a": a, "b": b}


def _int_mul_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    a = -_r(sp, {1: (2, 3), 2: (2, 6), 3: (4, 9)}, rng)
    b = _r(sp, {1: (2, 4), 2: (3, 6), 3: (4, 9)}, rng)
    return {"a": a, "b": b}


# ---------------- Class 8: squares ----------------
def _sq_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    return {"n": _r(sp, {1: (4, 7), 2: (6, 12), 3: (11, 16)}, rng)}


def _sq_root_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    n = _r(sp, {1: (4, 7), 2: (6, 12), 3: (11, 16)}, rng)
    return {"n": n, "N": n * n}


def _sq_grow_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    n = _r(sp, {1: (3, 5), 2: (5, 9), 3: (9, 14)}, rng)
    return {"n": n, "n1": n + 1}


# ---------------- Challenge puzzles (multi-step; asked for with "complex", "challenge", "tricky"...) ----------------
def _rect2sq_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    c = _r(sp, {1: (4, 5), 2: (5, 8), 3: (8, 12)}, rng)
    r = rng.randint(max(2, c - 4), c - 1)
    return {"r": r, "c": c}


def _grow_to_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    n = _r(sp, {1: (2, 4), 2: (4, 7), 3: (5, 9)}, rng)
    m = _r(sp, {1: (n + 2, n + 4), 2: (9, 12), 3: (12, 16)}, rng)
    m = max(m, n + 2)
    return {"n": n, "m": m, "N": m * m}


def _nearest_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    while True:  # the answer must not equal a typical mistake (the side, or the tiles to remove)
        hi = _r(sp, {1: (4, 6), 2: (6, 10), 3: (10, 15)}, rng)
        lo = hi - 1
        N = rng.randint(lo * lo + 2, hi * hi - 2)
        add = hi * hi - N
        if add not in (hi, N - lo * lo):
            return {"N": N, "lo": lo, "hi": hi}


def _int_multi_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    while True:
        a = -_r(sp, {1: (2, 5), 2: (3, 9), 3: (6, 15)}, rng)
        b = _r(sp, {1: (3, 8), 2: (6, 14), 3: (10, 20)}, rng)
        c = _r(sp, {1: (2, 6), 2: (5, 12), 3: (9, 22)}, rng)
        if len({abs(a), b, c}) == 3 and a + b - c != 0 and a + b != 0:
            return {"a": a, "b": b, "c": c}


def _co_rect_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    lim = {1: 4, 2: 5, 3: 6}[max(1, min(3, sp))]
    while True:
        x1, y1, x2, y2 = (_nz(rng, -lim, lim) for _ in range(4))
        if (
            abs(x1 - x2) >= 2
            and abs(y1 - y2) >= 2
            and abs(x1) != abs(y2)
            and len({x1, y1, x2, y2}) >= 3
            and (sp > 1 or min(x1, y1, x2, y2) >= -3)
        ):
            return {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "x": x1, "y": y2}


# ---------------- Question shapes: more kinds of question inside each topic (textbook exercise types) ----------------
def _units_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    while True:
        n = _r(
            sp, {1: (12, 29), 2: (21, 69), 3: (103, 989)}, rng
        )  # top level: 3 digits, where the trick really pays off
        if n % 10 in (2, 3, 4, 7, 8, 9):
            return {"n": n}


def _oddsum_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    k = _r(sp, {1: (4, 6), 2: (6, 10), 3: (10, 15)}, rng)
    return {"k": k, "last": 2 * k - 1}


def _perfect_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    r = _r(sp, {1: (4, 9), 2: (8, 15), 3: (13, 25)}, rng)
    sq = r * r
    offs = rng.sample([-3, -2, -1, 1, 2, 3, 4, 5], 2)
    nums = [sq] + [sq + o for o in offs]
    rng.shuffle(nums)
    return {"a": nums[0], "b": nums[1], "c": nums[2], "r": r}


def _count_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    if sp <= 1:
        return {"a": 1, "b": rng.choice([30, 50, 60, 80, 100])}
    lo = _r(sp, {2: (10, 40), 3: (40, 120)}, rng)
    hi = lo + _r(sp, {2: (50, 120), 3: (100, 300)}, rng)
    return {"a": lo, "b": hi}


def _squares_between(a: int, b: int) -> int:
    return _m.isqrt(b) - _m.isqrt(a - 1)


def _mult_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    m = rng.choice({1: [2, 3, 5], 2: [2, 3, 5, 6, 7], 3: [6, 10, 15, 14, 21]}[max(1, min(3, sp))])
    s = rng.choice({1: [2, 3], 2: [2, 3, 4, 6], 3: [3, 4, 5, 6]}[max(1, min(3, sp))])
    return {"N": m * s * s, "m": m, "s": s}


def _factors(n: int) -> list[int]:
    out: list[int] = []
    d = 2
    while n > 1:
        while n % d == 0:
            out.append(d)
            n //= d
        d += 1
    return out


def _missing_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    while True:
        a = -_r(sp, {1: (2, 6), 2: (3, 10), 3: (6, 15)}, rng)
        b = _r(sp, {1: (4, 9), 2: (6, 15), 3: (10, 25)}, rng)
        if a + b != 0 and b != abs(a) and abs(a + b) != b:
            return {"a": a, "m": b, "c": a + b}


def _order_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    lim = {1: 9, 2: 15, 3: 25}[max(1, min(3, sp))]
    while True:
        nums = rng.sample([v for v in range(-lim, lim + 1) if v], 4)
        neg = [v for v in nums if v < 0]
        if len(neg) >= 2:
            return {"n1": nums[0], "n2": nums[1], "n3": nums[2], "n4": nums[3]}


def _div_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    q = -_r(sp, {1: (2, 5), 2: (3, 9), 3: (6, 12)}, rng)
    b = _r(sp, {1: (2, 4), 2: (3, 6), 3: (4, 9)}, rng)
    return {"N": q * b, "b": b, "q": q}


def _pattern_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    while True:
        d = rng.choice(
            {1: [-2, -3, 2, 3], 2: [-3, -4, -5, 3, 4], 3: [-4, -6, -7, 5, 6]}[max(1, min(3, sp))]
        )
        a = rng.randint(-12, 12)
        seq = [a + i * d for i in range(5)]
        if min(seq) < 0 < max(seq) and seq[4] != 0:
            return {"t1": seq[0], "t2": seq[1], "t3": seq[2], "t4": seq[3], "d": d}


def _quad(x: int, y: int) -> int:
    return 1 if x > 0 and y > 0 else 2 if x < 0 < y else 3 if x < 0 and y < 0 else 4


def _quadrant_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    lim = {1: 4, 2: 6, 3: 6}[max(1, min(3, sp))]
    while True:
        x, y = _nz(rng, -lim, lim), _nz(rng, -lim, lim)
        if abs(x) != abs(y) and (sp > 1 or (x < 0 or y < 0)):
            return {"x": x, "y": y}


def _dist_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    lim = {1: 5, 2: 6, 3: 6}[max(1, min(3, sp))]
    while True:
        a, b1, b2 = rng.randint(-lim, lim), _nz(rng, -lim, lim), _nz(rng, -lim, lim)
        if b1 * b2 < 0 or (sp == 1 and b1 != b2):
            if rng.random() < 0.5:
                return {"x1": a, "y1": b1, "x2": a, "y2": b2}
            return {"x1": b1, "y1": a, "x2": b2, "y2": a}


def _reflect_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    lim = {1: 5, 2: 6, 3: 6}[max(1, min(3, sp))]
    while True:
        x, y = _nz(rng, -lim, lim), _nz(rng, -lim, lim)
        if abs(x) != abs(y):
            ax = rng.choice(["x", "y"])
            ans = (x, -y) if ax == "x" else (-x, y)
            return {"px": x, "py": y, "axis": ax, "x": ans[0], "y": ans[1]}


def _translate_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    lim = {1: 3, 2: 4, 3: 5}[max(1, min(3, sp))]
    while True:
        x0, y0 = rng.randint(-lim, lim), rng.randint(-lim, lim)
        dx, dy = _nz(rng, -lim, lim), _nz(rng, -lim, lim)
        x, y = x0 + dx, y0 + dy
        if abs(x) <= 6 and abs(y) <= 6 and abs(dx) != abs(dy) and (x, y) != (x0 + dy, y0 + dx):
            return {
                "x0": x0,
                "y0": y0,
                "dx": abs(dx),
                "dy": abs(dy),
                "xdir": "right" if dx > 0 else "left",
                "ydir": "up" if dy > 0 else "down",
                "x": x,
                "y": y,
                "sx": 1 if dx > 0 else -1,
                "sy": 1 if dy > 0 else -1,
            }


def _neq(v: int, ans: int) -> int:
    return v if v != ans else -999


# ---------------- Class 9: coordinates ----------------
def _nz(rng: random.Random, lo: int = -5, hi: int = 5) -> int:
    while True:
        v = rng.randint(lo, hi)
        if v:
            return v


def _co_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    lim = {1: 3, 2: 5, 3: 6}[max(1, min(3, sp))]
    while True:
        x, y = _nz(rng, -lim, lim), _nz(rng, -lim, lim)
        if abs(x) != abs(y) and (sp > 1 or x > 0 or y > 0):
            return {"x": x, "y": y}


def _co_mid_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    lim = {1: 4, 2: 6, 3: 6}[max(1, min(3, sp))]
    while True:
        x1, y1, x2, y2 = (rng.randint(-lim, lim) for _ in range(4))
        if (x1 + x2) % 2 or (y1 + y2) % 2 or (x1, y1) == (x2, y2) or x1 == x2 or y1 == y2:
            continue
        if sp == 1 and min(x1, y1, x2, y2) < -2:
            continue
        return {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "x": (x1 + x2) // 2, "y": (y1 + y2) // 2}


def _dir(v: int, pos: str, neg: str) -> str:
    return pos if v > 0 else neg


SPECS: dict[str, Spec] = {
    "int_add": Spec(
        "number",
        _int_add_pick,
        lambda p: p["a"] + p["b"],
        lambda p: [p["a"], p["b"]],
        lambda p: {
            "sign_flip": -(p["a"] + p["b"]),
            "added_sizes": abs(p["a"]) + p["b"],
            "stopped_at_zero": 0,
        },
        lambda p: {"to_zero": abs(p["a"]), "after_zero": p["b"] - abs(p["a"])},
    ),
    "int_sub": Spec(
        "number",
        _int_sub_pick,
        lambda p: p["a"] - p["b"],
        lambda p: [p["a"], p["b"]],
        lambda p: {"no_sign": p["b"] - p["a"], "added": p["a"] + p["b"]},
        lambda p: {"past_zero": p["b"] - p["a"]},
    ),
    "int_diff": Spec(
        "number",
        _int_diff_pick,
        lambda p: p["b"] - p["a"],
        lambda p: [p["a"], p["b"]],
        lambda p: {"subtracted_sizes": p["b"] + p["a"], "wrong_order": p["a"] - p["b"]},
        lambda p: {"to_zero": abs(p["a"])},
    ),
    "int_mul": Spec(
        "number",
        _int_mul_pick,
        lambda p: p["a"] * p["b"],
        lambda p: [p["a"], p["b"]],
        lambda p: {"sign_flip": -(p["a"] * p["b"]), "added": p["a"] + p["b"]},
        lambda p: {
            "repeat": " + ".join(f"({p['a']})" for _ in range(p["b"])) + f" = {p['a'] * p['b']}"
        },
    ),
    "sq_area": Spec(
        "number",
        _sq_pick,
        lambda p: p["n"] ** 2,
        lambda p: [p["n"]],
        lambda p: {"perimeter": 4 * p["n"] - 4, "doubled": 2 * p["n"]},
        lambda p: {},
    ),
    "sq_root": Spec(
        "number",
        _sq_root_pick,
        lambda p: p["n"],
        lambda p: [p["N"]],
        lambda p: {"halved": p["N"] // 2 if p["N"] % 2 == 0 else -999},
        lambda p: {
            "tries": ", ".join(f"{k}×{k}={k * k}" for k in range(max(2, p["n"] - 2), p["n"]))
        },
    ),
    "sq_grow": Spec(
        "number",
        _sq_grow_pick,
        lambda p: 2 * p["n"] + 1,
        lambda p: [p["n"], p["n1"]],
        lambda p: {"no_corner": 2 * p["n"], "total": p["n1"] ** 2},
        lambda p: {"small": p["n"] ** 2, "big": p["n1"] ** 2},
    ),
    "co_read": Spec(
        "point",
        _co_pick,
        lambda p: (p["x"], p["y"]),
        lambda p: [],
        lambda p: {
            "swapped": (p["y"], p["x"]),
            "sign_x": (-p["x"], p["y"]),
            "sign_y": (p["x"], -p["y"]),
        },
        lambda p: {},
    ),
    "co_plot": Spec(
        "plot",
        _co_pick,
        lambda p: (p["x"], p["y"]),
        lambda p: [p["x"], p["y"]],
        lambda p: {
            "swapped": (p["y"], p["x"]),
            "sign_x": (-p["x"], p["y"]),
            "sign_y": (p["x"], -p["y"]),
        },
        lambda p: {
            "x_dir": _dir(p["x"], "right", "left"),
            "x_abs": abs(p["x"]),
            "y_dir": _dir(p["y"], "up", "down"),
            "y_abs": abs(p["y"]),
        },
    ),
    "co_mid": Spec(
        "point",
        _co_mid_pick,
        lambda p: (p["x"], p["y"]),
        lambda p: [p["x1"], p["y1"], p["x2"], p["y2"]],
        lambda p: {
            "not_halved": (p["x1"] + p["x2"], p["y1"] + p["y2"]),
            "difference": (p["x2"] - p["x1"], p["y2"] - p["y1"]),
        },
        lambda p: {"sx": p["x1"] + p["x2"], "sy": p["y1"] + p["y2"]},
    ),
    # ----- challenge puzzles -----
    "sq_rect2sq": Spec(
        "number",
        _rect2sq_pick,
        lambda p: p["c"] * p["c"] - p["r"] * p["c"],
        lambda p: [p["r"], p["c"]],
        lambda p: {
            "total": p["c"] ** 2,
            "rows_only": p["c"] - p["r"],
            "short_side": (p["c"] - p["r"]) * p["r"],
        },
        lambda p: {"big": p["c"] ** 2, "have": p["r"] * p["c"], "gap": p["c"] - p["r"]},
    ),
    "sq_grow_to": Spec(
        "number",
        _grow_to_pick,
        lambda p: p["N"] - p["n"] ** 2,
        lambda p: [p["n"], p["N"]],
        lambda p: {
            "side_gap": p["m"] - p["n"],
            "squared_gap": (p["m"] - p["n"]) ** 2,
            "target_total": p["N"],
        },
        lambda p: {"small": p["n"] ** 2, "big": p["N"]},
    ),
    "sq_nearest": Spec(
        "number",
        _nearest_pick,
        lambda p: p["hi"] ** 2 - p["N"],
        lambda p: [p["N"]],
        lambda p: {
            "removed": p["N"] - p["lo"] ** 2,
            "the_square": p["hi"] ** 2,
            "the_side": p["hi"],
        },
        lambda p: {"lo2": p["lo"] ** 2, "hi2": p["hi"] ** 2},
    ),
    "int_multi": Spec(
        "number",
        _int_multi_pick,
        lambda p: p["a"] + p["b"] - p["c"],
        lambda p: [p["a"], p["b"], p["c"]],
        lambda p: {
            "sign_flip": -(p["a"] + p["b"] - p["c"]),
            "missed_drop": p["a"] + p["b"],
            "added_drop": p["a"] + p["b"] + p["c"],
        },
        lambda p: {"mid": p["a"] + p["b"]},
    ),
    "co_rect": Spec(
        "point",
        _co_rect_pick,
        lambda p: (p["x1"], p["y2"]),
        lambda p: [p["x1"], p["y1"], p["x2"], p["y2"]],
        lambda p: {
            "swapped": (p["y2"], p["x1"]),
            "opposite": (p["x2"], p["y1"]),
            "sign_x": (-p["x1"], p["y2"]),
        },
        lambda p: {},
    ),
}

SPECS.update(
    {
        "sq_units": Spec(
            "number",
            _units_pick,
            lambda p: p["n"] ** 2 % 10,
            lambda p: [p["n"]],
            lambda p: {
                "copied_digit": _neq(p["n"] % 10, p["n"] ** 2 % 10),
                "doubled": _neq(2 * p["n"] % 10, p["n"] ** 2 % 10),
            },
            lambda p: {"u": p["n"] % 10, "uu": (p["n"] % 10) ** 2},
        ),
        "sq_oddsum": Spec(
            "number",
            _oddsum_pick,
            lambda p: p["k"] ** 2,
            lambda p: [1, 3, 5, p["last"]],
            lambda p: {"last_term": p["last"], "doubled": 2 * p["k"], "used_last": p["last"] ** 2},
            lambda p: {},
        ),
        "sq_perfect": Spec(
            "number",
            _perfect_pick,
            lambda p: p["r"] ** 2,
            lambda p: [p["a"], p["b"], p["c"]],
            lambda p: {
                f"near_{i}": v
                for i, v in enumerate(
                    sorted(x for x in (p["a"], p["b"], p["c"]) if x != p["r"] ** 2)
                )
            },
            lambda p: {
                "sq": p["r"] ** 2,
                "lo2": (p["r"] - 1) ** 2,
                "hi2": (p["r"] + 1) ** 2,
                "r1": p["r"] - 1,
                "r2": p["r"] + 1,
            },
        ),
        "sq_count": Spec(
            "number",
            _count_pick,
            lambda p: _squares_between(p["a"], p["b"]),
            lambda p: [p["a"], p["b"]],
            lambda p: {
                "missed_one": _squares_between(p["a"], p["b"]) - 1,
                "extra_one": _squares_between(p["a"], p["b"]) + 1,
                "just_root": _neq(_m.isqrt(p["b"]), _squares_between(p["a"], p["b"])),
            },
            lambda p: {
                "first": _m.isqrt(p["a"] - 1) + 1,
                "last": _m.isqrt(p["b"]),
                "first2": (_m.isqrt(p["a"] - 1) + 1) ** 2,
                "last2": _m.isqrt(p["b"]) ** 2,
                "list": ", ".join(
                    str(k * k) for k in range(_m.isqrt(p["a"] - 1) + 1, _m.isqrt(p["b"]) + 1)
                ),
            },
        ),
        "sq_multiplier": Spec(
            "number",
            _mult_pick,
            lambda p: p["m"],
            lambda p: [p["N"]],
            lambda p: {
                "one_factor": _neq(_factors(p["m"])[0], p["m"]),
                "the_square": p["m"] * p["m"],
                "the_number": p["N"],
            },
            lambda p: {
                "factors": " × ".join(map(str, _factors(p["N"]))),
                "lonely": " × ".join(map(str, _factors(p["m"]))),
                "result": p["N"] * p["m"],
                "root": p["s"] * p["m"],
            },
        ),
        "int_missing": Spec(
            "number",
            _missing_pick,
            lambda p: p["m"],
            lambda p: [p["a"], p["c"]],
            lambda p: {
                "wrong_way": _neq(p["c"] + p["a"], p["m"]),
                "sign_flip": -p["m"],
                "the_total": _neq(p["c"], p["m"]),
            },
            lambda p: {"to_zero": abs(p["a"])},
        ),
        "int_order": Spec(
            "number",
            _order_pick,
            lambda p: min(p["n1"], p["n2"], p["n3"], p["n4"]),
            lambda p: [p["n1"], p["n2"], p["n3"], p["n4"]],
            lambda p: {
                "closest_to_zero": _neq(
                    max(v for v in (p["n1"], p["n2"], p["n3"], p["n4"]) if v < 0),
                    min(p["n1"], p["n2"], p["n3"], p["n4"]),
                ),
                "biggest": max(p["n1"], p["n2"], p["n3"], p["n4"]),
            },
            lambda p: {"order": ", ".join(map(str, sorted((p["n1"], p["n2"], p["n3"], p["n4"]))))},
        ),
        "int_div": Spec(
            "number",
            _div_pick,
            lambda p: p["q"],
            lambda p: [p["N"], p["b"]],
            lambda p: {"sign_flip": -p["q"], "subtracted": _neq(p["N"] - p["b"], p["q"])},
            lambda p: {"check": f"({p['q']}) × {p['b']} = {p['N']}"},
        ),
        "int_pattern": Spec(
            "number",
            _pattern_pick,
            lambda p: p["t4"] + p["d"],
            lambda p: [p["t1"], p["t2"], p["t3"], p["t4"]],
            lambda p: {
                "sign_flip": _neq(-(p["t4"] + p["d"]), p["t4"] + p["d"]),
                "wrong_way": p["t4"] - p["d"],
            },
            lambda p: {
                "step": ("+" if p["d"] > 0 else "−") + str(abs(p["d"])),
                "dabs": abs(p["d"]),
                "dir": "up" if p["d"] > 0 else "down",
            },
        ),
        "co_quadrant": Spec(
            "number",
            _quadrant_pick,
            lambda p: _quad(p["x"], p["y"]),
            lambda p: [p["x"], p["y"]],
            lambda p: {
                "swapped": _neq(_quad(p["y"], p["x"]), _quad(p["x"], p["y"])),
                "sign_x": _quad(-p["x"], p["y"]),
            },
            lambda p: {
                "xs": "positive (right)" if p["x"] > 0 else "negative (left)",
                "ys": "positive (up)" if p["y"] > 0 else "negative (down)",
            },
        ),
        "co_dist": Spec(
            "number",
            _dist_pick,
            lambda p: abs(p["x2"] - p["x1"]) + abs(p["y2"] - p["y1"]),
            lambda p: [p["x1"], p["y1"], p["x2"], p["y2"]],
            lambda p: {
                "subtracted_sizes": _neq(
                    abs(abs(p["x2"]) - abs(p["x1"])) + abs(abs(p["y2"]) - abs(p["y1"])),
                    abs(p["x2"] - p["x1"]) + abs(p["y2"] - p["y1"]),
                )
            },
            lambda p: {
                "same": "x" if p["x1"] == p["x2"] else "y",
                "v1": p["y1"] if p["x1"] == p["x2"] else p["x1"],
                "v2": p["y2"] if p["x1"] == p["x2"] else p["x2"],
                "a1": abs(p["y1"] if p["x1"] == p["x2"] else p["x1"]),
                "a2": abs(p["y2"] if p["x1"] == p["x2"] else p["x2"]),
            },
        ),
        "co_reflect": Spec(
            "point",
            _reflect_pick,
            lambda p: (p["x"], p["y"]),
            lambda p: [p["px"], p["py"]],
            lambda p: {
                "wrong_axis": (-p["px"], p["py"]) if p["axis"] == "x" else (p["px"], -p["py"]),
                "both": (-p["px"], -p["py"]),
                "unchanged": (p["px"], p["py"]),
            },
            lambda p: {
                "keeps": "x" if p["axis"] == "x" else "y",
                "flips": "y" if p["axis"] == "x" else "x",
                "kept": p["px"] if p["axis"] == "x" else p["py"],
                "other": "y" if p["axis"] == "x" else "x",
            },
        ),
        "co_translate": Spec(
            "point",
            _translate_pick,
            lambda p: (p["x"], p["y"]),
            lambda p: [p["x0"], p["y0"], p["dx"], p["dy"]],
            lambda p: {
                "swapped": (p["x0"] + p["sy"] * p["dy"], p["y0"] + p["sx"] * p["dx"]),
                "sign_x": (p["x0"] - p["sx"] * p["dx"], p["y"]),
                "sign_y": (p["x"], p["y0"] - p["sy"] * p["dy"]),
            },
            lambda p: {"xop": "+" if p["sx"] > 0 else "−", "yop": "+" if p["sy"] > 0 else "−"},
        ),
    }
)


# Each topic (level on the map) asks several SHAPES of question, so practice never feels like the same question twice.
# ---------------- v60: six more kinds, so the Learn path has a bigger, wider bank ----------------
def _end5_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    t = _r(sp, {1: (1, 4), 2: (3, 9), 3: (10, 19)}, rng)  # 15..45, 35..95, 105..195
    return {"n": 10 * t + 5, "t": t}


def _zeros_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    d = rng.randint(2, 9)
    z = {1: 1, 2: rng.choice([1, 2]), 3: rng.choice([2, 3])}[max(1, min(3, sp))]
    return {"d": d, "z": z, "n": d * 10**z}


def _identity_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    a = _r(sp, {1: (1, 3), 2: (2, 6), 3: (5, 9)}, rng)
    b = rng.randint(1, 4)
    return {"T": 10 * a, "b": b, "n": 10 * a + b}


def _estimate_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    while True:
        lo = _r(sp, {1: (3, 6), 2: (5, 10), 3: (9, 15)}, rng)
        N = rng.randint(lo * lo + 1, (lo + 1) ** 2 - 1)
        if _m.isqrt(N) ** 2 != N:
            return {"N": N, "lo": lo}


def _bodmas_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    c = _r(sp, {1: (10, 20), 2: (12, 30), 3: (20, 50)}, rng)
    a = rng.randint(2, 6 if sp <= 1 else 9)
    b = rng.randint(2, 6 if sp <= 1 else 9)
    return {"c": c, "a": a, "b": b, "an": -a}


def _area_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    while True:
        x1, x2 = sorted(rng.sample(range(-6, 7), 2))
        y1, y2 = sorted(rng.sample(range(-6, 7), 2))
        w, h = x2 - x1, y2 - y1
        if (
            2 <= w <= 9 and 2 <= h <= 9 and w != h and (x1 < 0 or y1 < 0)
        ):  # crosses an axis: the sign trap is real
            return {"x1": x1, "y1": y1, "x2": x2, "y2": y2}


SPECS.update(
    {
        # 35² = 3 × 4 = 12, then 25 → 1225
        "sq_end5": Spec(
            "number",
            _end5_pick,
            lambda p: p["n"] ** 2,
            lambda p: [p["n"]],
            lambda p: {
                "forgot_25": _neq(p["t"] * (p["t"] + 1), p["n"] ** 2),
                "t_squared": _neq(int(f"{p['t'] ** 2}25"), p["n"] ** 2),
                "doubled": _neq(2 * p["n"], p["n"] ** 2),
            },
            lambda p: {"t1": p["t"] + 1, "tt1": p["t"] * (p["t"] + 1)},
        ),
        # 300² = 9 followed by four zeros
        "sq_zeros": Spec(
            "number",
            _zeros_pick,
            lambda p: p["n"] ** 2,
            lambda p: [p["n"]],
            lambda p: {
                "same_zeros": _neq(p["d"] ** 2 * 10 ** p["z"], p["n"] ** 2),
                "doubled": _neq(2 * p["n"], p["n"] ** 2),
            },
            lambda p: {"dd": p["d"] ** 2, "zz": 2 * p["z"], "zeros": "0" * (2 * p["z"])},
        ),
        # (30 + 4)² = 900 + 240 + 16
        "sq_identity": Spec(
            "number",
            _identity_pick,
            lambda p: p["n"] ** 2,
            lambda p: [p["n"]],
            lambda p: {
                "no_middle": _neq(p["T"] ** 2 + p["b"] ** 2, p["n"] ** 2),
                "half_middle": _neq(p["T"] ** 2 + p["T"] * p["b"] + p["b"] ** 2, p["n"] ** 2),
            },
            lambda p: {
                "T2": p["T"] ** 2,
                "Tb": p["T"] * p["b"],
                "Tb2": 2 * p["T"] * p["b"],
                "b2": p["b"] ** 2,
            },
        ),
        # √50 lies between 7 and 8: the smaller one is 7
        "sq_estimate": Spec(
            "number",
            _estimate_pick,
            lambda p: p["lo"],
            lambda p: [p["N"]],
            lambda p: {"the_bigger": p["lo"] + 1, "halved": _neq(p["N"] // 2, p["lo"])},
            lambda p: {"hi": p["lo"] + 1, "lo2": p["lo"] ** 2, "hi2": (p["lo"] + 1) ** 2},
        ),
        # 20 + (−3) × 4: multiply first → 8
        "int_bodmas": Spec(
            "number",
            _bodmas_pick,
            lambda p: p["c"] - p["a"] * p["b"],
            lambda p: [p["c"], p["a"], p["b"]],
            lambda p: {
                "left_to_right": _neq((p["c"] - p["a"]) * p["b"], p["c"] - p["a"] * p["b"]),
                "sign_slip": _neq(p["c"] + p["a"] * p["b"], p["c"] - p["a"] * p["b"]),
            },
            lambda p: {"ab": p["a"] * p["b"], "nab": -p["a"] * p["b"]},
        ),
        # a rectangle from two opposite corners: width × height
        "co_area": Spec(
            "number",
            _area_pick,
            lambda p: (p["x2"] - p["x1"]) * (p["y2"] - p["y1"]),
            lambda p: [p["x1"], p["y1"], p["x2"], p["y2"]],
            lambda p: {
                "perimeter": _neq(
                    2 * ((p["x2"] - p["x1"]) + (p["y2"] - p["y1"])),
                    (p["x2"] - p["x1"]) * (p["y2"] - p["y1"]),
                ),
                "sign_slip": _neq(
                    abs(p["x2"] + p["x1"]) * abs(p["y2"] + p["y1"]),
                    (p["x2"] - p["x1"]) * (p["y2"] - p["y1"]),
                ),
                "added": _neq(
                    (p["x2"] - p["x1"]) + (p["y2"] - p["y1"]),
                    (p["x2"] - p["x1"]) * (p["y2"] - p["y1"]),
                ),
            },
            lambda p: {"w": p["x2"] - p["x1"], "h": p["y2"] - p["y1"]},
        ),
    }
)


# ---------------- v61: nine more kinds, so every level of the three chapters has at least four ----------------
def _tokens_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    while True:
        r = _r(sp, {1: (2, 6), 2: (3, 9), 3: (6, 14)}, rng)  # red = −1 tokens
        g = _r(sp, {1: (2, 6), 2: (3, 9), 3: (6, 14)}, rng)  # green = +1 tokens
        if r != g and abs(r - g) >= 2:
            return {"r": r, "g": g}


def _subneg_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    a = rng.choice(
        [v for v in range(*{1: (1, 8), 2: (-6, 10), 3: (-12, 15)}[max(1, min(3, sp))]) if v]
    )
    b = _r(sp, {1: (2, 5), 2: (2, 9), 3: (4, 12)}, rng)
    return {"a": a, "b": b}


def _negneg_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    return {
        "a": _r(sp, {1: (2, 5), 2: (2, 9), 3: (4, 12)}, rng),
        "b": _r(sp, {1: (2, 4), 2: (2, 8), 3: (3, 9)}, rng),
    }


def _gap_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    n = _r(sp, {1: (3, 6), 2: (5, 10), 3: (9, 15)}, rng)
    return {"n": n, "n2": n * n, "n12": (n + 1) ** 2}


def _border_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    return {"n": _r(sp, {1: (3, 5), 2: (4, 9), 3: (8, 14)}, rng)}


def _axis_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    ax = rng.choice(["x", "y"])
    d = _r(sp, {1: (2, 5), 2: (2, 7), 3: (3, 7)}, rng)
    sign = rng.choice([1, -1]) if sp > 1 else -1  # level 1: the negative side, where the trap is
    x, y = (sign * d, 0) if ax == "x" else (0, sign * d)
    return {
        "axis": ax,
        "d": d,
        "x": x,
        "y": y,
        "dir": ("right" if sign > 0 else "left") if ax == "x" else ("up" if sign > 0 else "down"),
    }


def _axisdist_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    lim = {1: 5, 2: 7, 3: 7}[max(1, min(3, sp))]
    while True:
        x, y = _nz(rng, -lim, lim), _nz(rng, -lim, lim)
        if abs(x) != abs(y) and (x < 0 or y < 0):
            return {"x": x, "y": y, "axis": rng.choice(["x", "y"])}


def _end_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    lim = {1: 4, 2: 6, 3: 7}[max(1, min(3, sp))]
    while True:
        x1, y1, x2, y2 = (rng.randint(-lim, lim) for _ in range(4))
        if (
            (x1 + x2) % 2 == 0
            and (y1 + y2) % 2 == 0
            and (x1, y1) != (x2, y2)
            and x1 != x2
            and y1 != y2
        ):
            return {
                "x1": x1,
                "y1": y1,
                "mx": (x1 + x2) // 2,
                "my": (y1 + y2) // 2,
                "x": x2,
                "y": y2,
            }


TRIPLE_STEPS = {1: [(3, 4), (4, 3), (6, 8), (8, 6)], 2: [(5, 12), (12, 5)], 3: [(9, 12), (12, 9)]}


def _diag_pick(sp: int, rng: random.Random) -> dict[str, Any]:
    sp = max(1, min(3, sp))
    pool = [t for lv in range(1, sp + 1) for t in TRIPLE_STEPS[lv]]
    while True:
        dx, dy = rng.choice(pool)
        x1, y1 = rng.randint(-10, 10 - dx), rng.randint(-10, 10 - dy)
        x2, y2 = x1 + dx, y1 + dy
        if rng.random() < 0.5:
            x1, x2 = x2, x1
        if rng.random() < 0.5:
            y1, y2 = y2, y1
        if min(x1, y1, x2, y2) < 0:  # crosses an axis somewhere: sizes alone won't do
            return {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "dx": dx, "dy": dy}


def _pneq(v: tuple[int, int], ans: tuple[int, int]) -> tuple[int, int]:
    return v if v != ans else (-999, -999)


SPECS.update(
    {
        # 7 red (−1) and 4 green (+1) tokens: 4 zero pairs cancel, 3 red are left → −3
        "int_tokens": Spec(
            "number",
            _tokens_pick,
            lambda p: p["g"] - p["r"],
            lambda p: [p["r"], p["g"]],
            lambda p: {"counted_all": p["g"] + p["r"], "sign_flip": p["r"] - p["g"]},
            lambda p: {
                "pairs": min(p["r"], p["g"]),
                "left": abs(p["g"] - p["r"]),
                "leftcol": "red" if p["r"] > p["g"] else "green",
                "leftsign": "−" if p["r"] > p["g"] else "+",
            },
        ),
        # 5 − (−3): taking away a minus is adding → 8
        "int_subneg": Spec(
            "number",
            _subneg_pick,
            lambda p: p["a"] + p["b"],
            lambda p: [p["a"], -p["b"]],  # the story shows −b
            lambda p: {
                "took_away": p["a"] - p["b"],
                "sign_flip": _neq(-(p["a"] + p["b"]), p["a"] + p["b"]),
            },
            lambda p: {"ab": p["a"] + p["b"]},
        ),
        # (−4) × (−6) = 24
        "int_negneg": Spec(
            "number",
            _negneg_pick,
            lambda p: p["a"] * p["b"],
            lambda p: [-p["a"], -p["b"]],  # the story shows −a, −b
            lambda p: {"sign_flip": -p["a"] * p["b"], "added": -(p["a"] + p["b"])},
            lambda p: {"ab": p["a"] * p["b"], "b1": p["b"] - 1, "less": (p["b"] - 1) * p["a"]},
        ),
        # between 7² = 49 and 8² = 64 there are 2 × 7 = 14 numbers
        "sq_gap": Spec(
            "number",
            _gap_pick,
            lambda p: 2 * p["n"],
            lambda p: [p["n"] ** 2, (p["n"] + 1) ** 2],
            lambda p: {"the_difference": 2 * p["n"] + 1, "one_short": 2 * p["n"] - 1},
            lambda p: {
                "n1": p["n"] + 1,
                "n2": p["n"] ** 2,
                "n12": (p["n"] + 1) ** 2,
                "diff": 2 * p["n"] + 1,
                "two_n": 2 * p["n"],
            },
        ),
        # a path one tile wide round an n × n garden: (n + 2)² − n² = 4n + 4
        "sq_border": Spec(
            "number",
            _border_pick,
            lambda p: 4 * p["n"] + 4,
            lambda p: [p["n"]],
            lambda p: {
                "no_corners": 4 * p["n"],
                "big_square": (p["n"] + 2) ** 2,
                "one_side": p["n"] + 2,
            },
            lambda p: {
                "m": p["n"] + 2,
                "big": (p["n"] + 2) ** 2,
                "small": p["n"] ** 2,
                "four_n": 4 * p["n"],
            },
        ),
        # 5 units left of the origin, on the x-axis: (−5, 0)
        "co_axis": Spec(
            "point",
            _axis_pick,
            lambda p: (p["x"], p["y"]),
            lambda p: [p["d"]],
            lambda p: {
                "swapped": _pneq((p["y"], p["x"]), (p["x"], p["y"])),
                "sign": (-p["x"], -p["y"]),
                "no_zero": (p["d"], p["d"]),
            },
            lambda p: {
                "zero": "y" if p["axis"] == "x" else "x",
                "moves": p["axis"],
                "val": p["x"] if p["axis"] == "x" else p["y"],
            },
        ),
        # how far is (−3, 5) from the x-axis? |y| = 5
        "co_axisdist": Spec(
            "number",
            _axisdist_pick,
            lambda p: abs(p["y"]) if p["axis"] == "x" else abs(p["x"]),
            lambda p: [p["x"], p["y"]],
            lambda p: {
                "other": abs(p["x"]) if p["axis"] == "x" else abs(p["y"]),
                "signed": (p["y"] if p["axis"] == "x" else p["x"])
                if (p["y"] if p["axis"] == "x" else p["x"]) < 0
                else -999,
                "added": abs(p["x"]) + abs(p["y"]),
            },
            lambda p: {
                "use": "y" if p["axis"] == "x" else "x",
                "skip": "x" if p["axis"] == "x" else "y",
                "val": p["y"] if p["axis"] == "x" else p["x"],
                "dir": "up or down" if p["axis"] == "x" else "left or right",
            },
        ),
        # midpoint M and one end A → the other end B = 2M − A
        "co_end": Spec(
            "point",
            _end_pick,
            lambda p: (p["x"], p["y"]),
            lambda p: [p["x1"], p["y1"], p["mx"], p["my"]],
            lambda p: {
                "added": _pneq((p["x1"] + p["mx"], p["y1"] + p["my"]), (p["x"], p["y"])),
                "the_step": _pneq((p["mx"] - p["x1"], p["my"] - p["y1"]), (p["x"], p["y"])),
                "the_midpoint": _pneq((p["mx"], p["my"]), (p["x"], p["y"])),
            },
            lambda p: {"stx": p["mx"] - p["x1"], "sty": p["my"] - p["y1"]},
        ),
        # from (−1, 2) to (2, 6): across 3, up 4, straight line 5
        "co_diag": Spec(
            "number",
            _diag_pick,
            lambda p: _m.isqrt(p["dx"] ** 2 + p["dy"] ** 2),
            lambda p: [p["x1"], p["y1"], p["x2"], p["y2"]],
            lambda p: {
                "added": p["dx"] + p["dy"],
                "no_root": p["dx"] ** 2 + p["dy"] ** 2,
                "longer_side": max(p["dx"], p["dy"]),
            },
            lambda p: {"dx2": p["dx"] ** 2, "dy2": p["dy"] ** 2, "ss": p["dx"] ** 2 + p["dy"] ** 2},
        ),
    }
)


SHAPES = {
    # v60: the new kinds come AFTER the existing ones, so a topic still opens on its familiar first question
    "sq_area": ["sq_area", "sq_units", "sq_perfect", "sq_zeros", "sq_end5", "sq_identity"],
    "sq_root": ["sq_root", "sq_count", "sq_multiplier", "sq_perfect", "sq_estimate"],
    "sq_grow": ["sq_grow", "sq_oddsum", "sq_gap", "sq_border"],
    "int_add": ["int_add", "int_missing", "int_order", "int_tokens"],
    "int_sub": ["int_sub", "int_pattern", "int_order", "int_subneg"],
    "int_mul": ["int_mul", "int_div", "int_bodmas", "int_negneg"],
    "int_diff": ["int_diff", "int_missing"],
    "co_read": ["co_read", "co_quadrant", "co_axis", "co_axisdist"],
    "co_plot": ["co_plot", "co_reflect", "co_translate", "co_area"],
    "co_mid": ["co_mid", "co_dist", "co_end", "co_diag"],
}
SHAPE_TOPIC = {s: t for t, ss in SHAPES.items() for s in ss if s != t}


# ---------------- A multi-step problem designed on request (by GPT, or by the engine), every step worked out by the engine ----------------
MULTI_GRADE: contextvars.ContextVar[int] = contextvars.ContextVar(
    "multi_grade", default=8
)  # v66: set by the controller


def _multi_pick(spice: int, rng: random.Random) -> dict[str, Any]:
    """v66: a puzzle of THE CHILD'S class (it used to pick class 7, 8 or 9 at random: integers in the squares chapter)."""
    return engine_compose(MULTI_GRADE.get(), {"place": "at the fair"}, [], rng)


def _multi_facts(p: dict[str, Any]) -> dict[str, Any]:
    st = p["steps"]
    plain = [f"Step {i + 1}: {x['say']}" for i, x in enumerate(st)]
    vals = [x["value"] for x in st]
    worked = [f"{x['say']} **{pretty(x['calc'], vals, x['say'])} = {x['value']}**" for x in st]
    f = {
        "title": p["title"],
        "n_steps": str(len(st)),
        "h1": f"It takes {len(st)} steps. {plain[0]}",
        "h2": " ".join(plain[:2]),
        "h3": " ".join(plain[:-1]) + f" Last: {st[-1]['say']}",
        "w1": worked[0],
        "w2": worked[1] if len(st) > 2 else "",
        "w3": worked[2] if len(st) > 3 else "",
        "w_last": worked[-1],
    }
    return f


SPECS["ai_multi"] = Spec(
    "number",
    _multi_pick,
    lambda p: p["answer"],
    lambda p: [],
    lambda p: (
        {"stopped_early": p["steps"][-2]["value"]}
        if len(p["steps"]) > 1 and p["steps"][-2]["value"] != p["answer"]
        else {}
    ),
    _multi_facts,
)


def fit(cid: str, nums: list[int], extra: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Turn numbers the AI (or the child) chose into this shape's parameters, or None if they don't make a good question."""
    n = list(nums)
    try:
        if cid == "sq_units" and n and 11 <= abs(n[0]) <= 999 and abs(n[0]) % 10:
            return {"n": abs(n[0])}
        # v60 kinds
        if cid == "sq_end5" and n and 15 <= abs(n[0]) <= 195 and abs(n[0]) % 10 == 5:
            return {"n": abs(n[0]), "t": abs(n[0]) // 10}
        if cid == "sq_zeros" and n:
            v = abs(n[0])
            for z in (1, 2, 3):
                if v % 10**z == 0 and 2 <= v // 10**z <= 9 and v == (v // 10**z) * 10**z:
                    return {"d": v // 10**z, "z": z, "n": v}
            return None
        if cid == "sq_identity" and n and 11 <= abs(n[0]) <= 99 and 1 <= abs(n[0]) % 10 <= 4:
            v = abs(n[0])
            return {"T": 10 * (v // 10), "b": v % 10, "n": v}
        if (
            cid == "sq_estimate"
            and n
            and 5 <= abs(n[0]) <= 400
            and _m.isqrt(abs(n[0])) ** 2 != abs(n[0])
        ):
            return {"N": abs(n[0]), "lo": _m.isqrt(abs(n[0]))}
        if (
            cid == "int_bodmas"
            and len(n) >= 3
            and n[0] > 0
            and 2 <= abs(n[1]) <= 9
            and 2 <= abs(n[2]) <= 9
        ):
            return {"c": n[0], "a": abs(n[1]), "b": abs(n[2]), "an": -abs(n[1])}
        if cid == "co_area" and len(n) >= 4:
            x1, x2 = sorted((n[0], n[2]))
            y1, y2 = sorted((n[1], n[3]))
            return (
                {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
                if x2 > x1 and y2 > y1 and max(map(abs, (x1, x2, y1, y2))) <= 9
                else None
            )
        # v61 kinds
        if (
            cid == "int_tokens"
            and len(n) >= 2
            and n[0] > 0
            and n[1] > 0
            and n[0] != n[1]
            and max(n[:2]) <= 20
        ):
            return {"r": n[0], "g": n[1]}
        if cid == "int_subneg" and len(n) >= 2 and n[1] and abs(n[0]) <= 30 and abs(n[1]) <= 20:
            return {"a": n[0], "b": abs(n[1])}
        if (
            cid == "int_negneg"
            and len(n) >= 2
            and n[0]
            and n[1]
            and max(abs(n[0]), abs(n[1])) <= 15
        ):
            return {"a": abs(n[0]), "b": abs(n[1])}
        if (
            cid == "sq_gap"
            and n
            and n[0] > 0
            and _m.isqrt(n[0]) ** 2 == n[0]
            and 2 <= _m.isqrt(n[0]) <= 30
        ):
            k = _m.isqrt(n[0])
            return (
                {"n": k, "n2": k * k, "n12": (k + 1) ** 2}
                if len(n) < 2 or n[1] == (k + 1) ** 2
                else None
            )
        if cid == "sq_border" and n and 2 <= abs(n[0]) <= 30:
            return {"n": abs(n[0])}
        if cid == "co_axis" and n and 1 <= abs(n[0]) <= 7:
            ax = (extra or {}).get("axis") if (extra or {}).get("axis") in ("x", "y") else "x"
            d = abs(n[0])
            sign = -1 if n[0] < 0 or (extra or {}).get("dir") in ("left", "down") else 1
            x, y = (sign * d, 0) if ax == "x" else (0, sign * d)
            return {
                "axis": ax,
                "d": d,
                "x": x,
                "y": y,
                "dir": ("right" if sign > 0 else "left")
                if ax == "x"
                else ("up" if sign > 0 else "down"),
            }
        if (
            cid == "co_axisdist"
            and len(n) >= 2
            and n[0]
            and n[1]
            and max(abs(n[0]), abs(n[1])) <= 9
        ):
            ax = (extra or {}).get("axis") if (extra or {}).get("axis") in ("x", "y") else "x"
            return {"x": n[0], "y": n[1], "axis": ax}
        if cid == "co_end" and len(n) >= 4:
            x1, y1, mx, my = n[:4]
            x, y = 2 * mx - x1, 2 * my - y1
            return (
                {"x1": x1, "y1": y1, "mx": mx, "my": my, "x": x, "y": y}
                if max(map(abs, (x, y, x1, y1))) <= 9 and (x1, y1) != (mx, my)
                else None
            )
        if cid == "co_diag" and len(n) >= 4:
            dx, dy = abs(n[2] - n[0]), abs(n[3] - n[1])
            c2 = dx * dx + dy * dy
            if dx and dy and _m.isqrt(c2) ** 2 == c2 and max(map(abs, n[:4])) <= 10:
                return {"x1": n[0], "y1": n[1], "x2": n[2], "y2": n[3], "dx": dx, "dy": dy}
            return None
        if cid == "sq_oddsum" and n:
            last = max(abs(v) for v in n)
            return {"k": (last + 1) // 2, "last": last} if last % 2 and 5 <= last <= 39 else None
        if cid == "sq_perfect" and len(n) >= 3:
            sq = [v for v in n[:3] if v > 0 and _m.isqrt(v) ** 2 == v]
            if len(sq) == 1 and len(set(n[:3])) == 3 and max(n[:3]) <= 900:
                return {"a": n[0], "b": n[1], "c": n[2], "r": _m.isqrt(sq[0])}
            return None
        if cid == "sq_count" and len(n) >= 1:
            a, b = (1, abs(n[0])) if len(n) == 1 else sorted(abs(v) for v in n[:2])
            a = max(1, a)
            return (
                {"a": a, "b": b}
                if b - a >= 10 and b <= 1000 and _squares_between(a, b) >= 2
                else None
            )
        if cid == "sq_multiplier" and n:
            N = abs(n[0])
            if not 8 <= N <= 2000:
                return None
            m = 1
            for f in set(_factors(N)):
                if _factors(N).count(f) % 2:
                    m *= f
            return {"N": N, "m": m, "s": _m.isqrt(N // m)} if m > 1 and m <= 30 else None
        if cid == "int_missing" and len(n) >= 2 and n[0] < 0 and n[1] != n[0]:
            return {"a": n[0], "m": n[1] - n[0], "c": n[1]} if 0 < n[1] - n[0] <= 40 else None
        if (
            cid == "int_order"
            and len(n) >= 4
            and len(set(n[:4])) == 4
            and sum(v < 0 for v in n[:4]) >= 2
        ):
            return (
                {"n1": n[0], "n2": n[1], "n3": n[2], "n4": n[3]}
                if max(map(abs, n[:4])) <= 40
                else None
            )
        if cid == "int_div" and len(n) >= 2 and n[1] and n[0] % n[1] == 0 and n[0] * n[1] < 0:
            return {"N": n[0], "b": abs(n[1]), "q": n[0] // abs(n[1])} if abs(n[0]) <= 120 else None
        if cid == "int_pattern" and len(n) >= 4:
            d = n[1] - n[0]
            if d and all(n[i + 1] - n[i] == d for i in range(3)) and abs(d) <= 9:
                return {"t1": n[0], "t2": n[1], "t3": n[2], "t4": n[3], "d": d}
            return None
        if (
            cid == "co_quadrant"
            and len(n) >= 2
            and n[0]
            and n[1]
            and max(abs(n[0]), abs(n[1])) <= 7
        ):
            return {"x": n[0], "y": n[1]}
        if (
            cid == "co_dist"
            and len(n) >= 4
            and max(map(abs, n[:4])) <= 7
            and (n[0] == n[2]) != (n[1] == n[3])
        ):
            return {"x1": n[0], "y1": n[1], "x2": n[2], "y2": n[3]}
        if cid == "co_reflect" and len(n) >= 2 and n[0] and n[1] and max(abs(n[0]), abs(n[1])) <= 7:
            ax = (extra or {}).get("axis", "x")
            ax = ax if ax in ("x", "y") else "x"
            return {
                "px": n[0],
                "py": n[1],
                "axis": ax,
                "x": n[0] if ax == "x" else -n[0],
                "y": -n[1] if ax == "x" else n[1],
            }
        if cid == "co_translate" and len(n) >= 4:
            x0, y0, dx, dy = n[:4]
            x, y = x0 + dx, y0 + dy
            if dx and dy and abs(x) <= 7 and abs(y) <= 7 and max(abs(x0), abs(y0)) <= 7:
                return {
                    "x0": x0,
                    "y0": y0,
                    "dx": abs(dx),
                    "dy": abs(dy),
                    "xdir": "right" if dx > 0 else "left",
                    "ydir": "up" if dy > 0 else "down",
                    "x": x,
                    "y": y,
                    "sx": 1 if dx > 0 else -1,
                    "sy": 1 if dy > 0 else -1,
                }
            return None
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    from app.features.engine.examples import _from_numbers  # examples imports this module

    if cid in CHALLENGES:
        return from_numbers(cid, nums)
    return _from_numbers(cid, nums)


# Challenge puzzles are optional detours: they never block the certificate, and a solved one is listed on it.
CHALLENGES = ["sq_rect2sq", "sq_grow_to", "sq_nearest", "int_multi", "co_rect", "ai_multi"]
CHALLENGE_FOR = {
    "sq_area": ["sq_rect2sq", "sq_grow_to", "sq_nearest"],
    "sq_root": ["sq_grow_to", "sq_nearest", "sq_rect2sq"],
    "sq_grow": ["sq_grow_to", "sq_rect2sq", "sq_nearest"],
    "int_add": ["int_multi"],
    "int_sub": ["int_multi"],
    "int_diff": ["int_multi"],
    "int_mul": ["int_multi"],
    "co_read": ["co_rect"],
    "co_plot": ["co_rect"],
    "co_mid": ["co_rect"],
}
for _c in CHALLENGES:
    CHALLENGE_FOR[_c] = [k for k in CHALLENGES if k[:3] == _c[:3]]


def from_numbers(cid: str, nums: list[int]) -> dict[str, Any] | None:
    """A challenge built from the numbers the child (or the AI) asked for, if they make sense."""
    n = [abs(x) for x in nums]
    if cid in ("sq_grow_to",) and len(n) >= 3 and n[0] == n[1]:
        n = n[1:]  # "a 5 x 5 square" names the side twice
    if cid == "sq_rect2sq" and len(n) >= 2:
        r, c = sorted(n[:2])
        return {"r": r, "c": c} if 1 <= r < c <= 15 else None
    if cid == "sq_grow_to" and len(n) >= 2:
        a, b = n[0], n[1]
        root = round(b**0.5)
        m = root if root * root == b and b > 16 else b if b <= 16 else None
        if m and 1 <= a < m <= 16:
            return {"n": a, "m": m, "N": m * m}
        return None
    if cid == "sq_nearest" and n:
        N = n[0]
        lo = int(N**0.5)
        if 5 <= N <= 250 and lo * lo != N:
            return {"N": N, "lo": lo, "hi": lo + 1}
        return None
    if cid == "int_multi" and len(nums) >= 3:
        a, b, c = nums[0], abs(nums[1]), abs(nums[2])
        return {"a": a, "b": b, "c": c} if max(abs(a), b, c) <= 30 and b and c else None
    if cid == "co_rect" and len(nums) >= 4:
        x1, y1, x2, y2 = nums[:4]
        if max(map(abs, nums[:4])) <= 6 and x1 != x2 and y1 != y2:
            return {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "x": x1, "y": y2}
    return None


def show(v: Any) -> str:
    if isinstance(v, tuple):
        return f"({v[0]}, {v[1]})"
    return str(v)


def all_facts(cid: str, p: dict[str, Any]) -> dict[str, str]:
    s = SPECS[cid]
    ans = s.answer(p)
    f = {
        "unit": "tiles",
        "unit_one": "tile",
    }  # what's being counted in square stories (a story can override)
    f.update({k: str(v) for k, v in p.items() if not isinstance(v, (list, dict))})
    f.update({k: str(v) for k, v in s.facts(p).items()})
    f["answer"] = show(ans)
    return f


def check(cid: str, p: dict[str, Any], value: Any) -> dict[str, Any]:
    s = SPECS[cid]
    ans = s.answer(p)
    if value == ans:
        return {"result": "correct", "answer": ans}
    for mid, wv in s.wrong(p).items():
        if value == wv:
            return {"result": "misconception", "id": mid, "answer": ans}
    out: dict[str, Any] = {"result": "wrong", "answer": ans}
    if isinstance(ans, (int, float)) and isinstance(value, (int, float)):
        out["direction"] = "high" if value > ans else "low"
    return out


def answer_strings(cid: str, p: dict[str, Any]) -> list[str]:
    """Text forms of the answer, for leak checks."""
    ans = SPECS[cid].answer(p)
    if isinstance(ans, tuple):
        return [f"({ans[0]}, {ans[1]})", f"({ans[0]},{ans[1]})"]
    return [str(ans)]


# ---------------- Back to basics (SPEC: "start from the foundation when stuck") ----------------
# Each concept has a 3-step ladder of tiny problems that rebuild the idea from the bottom.
# Every step: what to say, the answer kind, the answer (checked in Python), and the widget to show.
def _step(
    say: str,
    kind: str,
    answer: Any,
    widget: str,
    concept: str,
    choices: list[str] | None = None,
    **params: Any,
) -> dict[str, Any]:
    return {
        "say": say,
        "kind": kind,
        "answer": answer,
        "choices": choices,
        "widget": {"type": widget, "params": {"concept": concept, **params}},
    }


BASICS: dict[str, tuple[str, Callable[[], list[dict[str, Any]]]]] = {
    "int_add": (
        "Crossing zero on the number line",
        lambda: [
            _step(
                "Which is **warmer**: -3°C or 2°C?",
                "choice",
                "2",
                "number_line",
                "int_diff",
                ["-3", "2"],
                a=-3,
                b=2,
            ),
            _step(
                "Start at **-3** and move **3** steps up. Where do you land?",
                "number",
                0,
                "number_line",
                "int_add",
                a=-3,
                b=3,
            ),
            _step(
                "Start at **-3** and move **5** steps up. Where now?",
                "number",
                2,
                "number_line",
                "int_add",
                a=-3,
                b=5,
            ),
        ],
    ),
    "int_sub": (
        "Going below zero",
        lambda: [
            _step(
                "Start at **3** and go down **3**. Where are you?",
                "number",
                0,
                "number_line",
                "int_sub",
                a=3,
                b=3,
            ),
            _step(
                "Start at **0** and go down **2**. Where are you?",
                "number",
                -2,
                "number_line",
                "int_sub",
                a=0,
                b=2,
            ),
            _step(
                "Start at **3** and go down **5**. Where now?",
                "number",
                -2,
                "number_line",
                "int_sub",
                a=3,
                b=5,
            ),
        ],
    ),
    "int_mul": (
        "Multiplying as repeated jumps",
        lambda: [
            _step(
                "Warm-up: what is **3 + 3 + 3 + 3**? (That's 3 × 4.)",
                "number",
                12,
                "number_line",
                "int_mul",
                a=3,
                b=4,
            ),
            _step(
                "It drops **1°C** every hour for **3** hours. Total change? (-1) × 3 = ?",
                "number",
                -3,
                "number_line",
                "int_mul",
                a=-1,
                b=3,
            ),
            _step(
                "Now **(-2) × 3** = (-2) + (-2) + (-2) = ?",
                "number",
                -6,
                "number_line",
                "int_mul",
                a=-2,
                b=3,
            ),
        ],
    ),
    "int_diff": (
        "Measuring a gap across zero",
        lambda: [
            _step(
                "How many steps from **0** up to **4**?",
                "number",
                4,
                "number_line",
                "int_diff",
                a=0,
                b=4,
            ),
            _step(
                "How many steps from **-3** up to **0**?",
                "number",
                3,
                "number_line",
                "int_diff",
                a=-3,
                b=0,
            ),
            _step(
                "So how many steps from **-3** up to **4**?",
                "number",
                7,
                "number_line",
                "int_diff",
                a=-3,
                b=4,
            ),
        ],
    ),
    "sq_area": (
        "Rows times columns",
        lambda: [
            _step(
                "A **2 by 2** square of tiles. How many tiles?",
                "number",
                4,
                "square_tiles",
                "sq_area",
                n=2,
            ),
            _step(
                "A **3 by 3** square. How many tiles?", "number", 9, "square_tiles", "sq_area", n=3
            ),
            _step(
                "A **5 by 5** square. How many tiles?", "number", 25, "square_tiles", "sq_area", n=5
            ),
        ],
    ),
    "sq_root": (
        "Undoing a square",
        lambda: [
            _step("Warm-up: what is **4 × 4**?", "number", 16, "square_tiles", "sq_area", n=4),
            _step(
                "**9** tiles make a square. How many along one side?",
                "number",
                3,
                "square_tiles",
                "sq_root",
                n=3,
                N=9,
            ),
            _step(
                "**36** tiles make a square. How many along one side?",
                "number",
                6,
                "square_tiles",
                "sq_root",
                n=6,
                N=36,
            ),
        ],
    ),
    "sq_grow": (
        "How squares grow",
        lambda: [
            _step(
                "A **2 by 2** square has how many tiles?",
                "number",
                4,
                "square_tiles",
                "sq_area",
                n=2,
            ),
            _step(
                "A **3 by 3** square has how many tiles?",
                "number",
                9,
                "square_tiles",
                "sq_area",
                n=3,
            ),
            _step(
                "So going from 2 by 2 to 3 by 3, how many **extra** tiles?",
                "number",
                5,
                "square_tiles",
                "sq_grow",
                n=2,
                n1=3,
            ),
        ],
    ),
    "co_read": (
        "Reading one axis at a time",
        lambda: [
            _step(
                "This dot sits on the x-axis. What are its coordinates? (Across first, then up/down.)",
                "point",
                (3, 0),
                "coord_grid",
                "co_read",
                x=3,
                y=0,
            ),
            _step(
                "This one sits on the y-axis. Coordinates?",
                "point",
                (0, -2),
                "coord_grid",
                "co_read",
                x=0,
                y=-2,
            ),
            _step(
                "Now both: what are this dot's coordinates?",
                "point",
                (2, 1),
                "coord_grid",
                "co_read",
                x=2,
                y=1,
            ),
        ],
    ),
    "co_plot": (
        "Across, then up or down",
        lambda: [
            _step(
                "Plot **(3, 0)**: 3 across, 0 up.",
                "plot",
                (3, 0),
                "coord_grid",
                "co_plot",
                x=3,
                y=0,
            ),
            _step(
                "Plot **(0, -2)**: 0 across, 2 down.",
                "plot",
                (0, -2),
                "coord_grid",
                "co_plot",
                x=0,
                y=-2,
            ),
            _step("Plot **(2, 3)**.", "plot", (2, 3), "coord_grid", "co_plot", x=2, y=3),
        ],
    ),
    "co_mid": (
        "Halfway, one axis at a time",
        lambda: [
            _step(
                "Halfway between **(0, 0)** and **(4, 0)**?",
                "point",
                (2, 0),
                "coord_grid",
                "co_mid",
                x1=0,
                y1=0,
                x2=4,
                y2=0,
                x=2,
                y=0,
            ),
            _step(
                "Halfway between **(-4, 0)** and **(2, 0)**? (Add, then halve.)",
                "point",
                (-1, 0),
                "coord_grid",
                "co_mid",
                x1=-4,
                y1=0,
                x2=2,
                y2=0,
                x=-1,
                y=0,
            ),
            _step(
                "Halfway between **(0, 0)** and **(4, 2)**?",
                "point",
                (2, 1),
                "coord_grid",
                "co_mid",
                x1=0,
                y1=0,
                x2=4,
                y2=2,
                x=2,
                y=1,
            ),
        ],
    ),
    # challenge puzzles: rebuild the two ideas each one joins together
    "sq_rect2sq": (
        "Rectangles into squares",
        lambda: [
            _step(
                "A **2 by 3** rectangle: 2 rows of 3. How many tiles?",
                "number",
                6,
                "square_tiles",
                "sq_area",
                rows=2,
                cols=3,
            ),
            _step(
                "A **3 by 3** square. How many tiles?", "number", 9, "square_tiles", "sq_area", n=3
            ),
            _step(
                "So how many tiles turn the 2 by 3 rectangle into a 3 by 3 square?",
                "number",
                3,
                "square_tiles",
                "sq_rect2sq",
                r=2,
                c=3,
            ),
        ],
    ),
    "sq_grow_to": (
        "Square, then take away",
        lambda: [
            _step(
                "A **2 by 2** square has how many tiles?",
                "number",
                4,
                "square_tiles",
                "sq_area",
                n=2,
            ),
            _step(
                "A **5 by 5** square has how many tiles?",
                "number",
                25,
                "square_tiles",
                "sq_area",
                n=5,
            ),
            _step(
                "So growing the 2 by 2 into a 5 by 5 needs how many **extra** tiles?",
                "number",
                21,
                "square_tiles",
                "sq_grow_to",
                n=2,
                m=5,
                N=25,
            ),
        ],
    ),
    "sq_nearest": (
        "The squares in between",
        lambda: [
            _step(
                "A **3 by 3** square has how many tiles?",
                "number",
                9,
                "square_tiles",
                "sq_area",
                n=3,
            ),
            _step(
                "A **4 by 4** square has how many tiles?",
                "number",
                16,
                "square_tiles",
                "sq_area",
                n=4,
            ),
            _step(
                "You have **12** tiles. How many more make the 4 by 4 square?",
                "number",
                4,
                "square_tiles",
                "sq_nearest",
                N=12,
                lo=3,
                hi=4,
            ),
        ],
    ),
    "int_multi": (
        "One move at a time",
        lambda: [
            _step(
                "Start at **-3** and go **up 5**. Where are you?",
                "number",
                2,
                "number_line",
                "int_add",
                a=-3,
                b=5,
            ),
            _step(
                "Start at **2** and go **down 6**. Where are you?",
                "number",
                -4,
                "number_line",
                "int_sub",
                a=2,
                b=6,
            ),
            _step(
                "So: start at **-3**, up **5**, then down **6**. Where do you end?",
                "number",
                -4,
                "number_line",
                "int_multi",
                a=-3,
                b=5,
                c=6,
            ),
        ],
    ),
    "co_rect": (
        "Corners that line up",
        lambda: [
            _step(
                "Plot **(1, 3)**: 1 across, 3 up.",
                "plot",
                (1, 3),
                "coord_grid",
                "co_plot",
                x=1,
                y=3,
            ),
            _step(
                "Plot **(4, 3)**. Same height as (1, 3)?",
                "plot",
                (4, 3),
                "coord_grid",
                "co_plot",
                x=4,
                y=3,
            ),
            _step(
                "A rectangle has corners (-2, -1), (3, -1) and (3, 2). Where is the 4th corner?",
                "point",
                (-2, 2),
                "coord_grid",
                "co_rect",
                x1=-2,
                y1=-1,
                x2=3,
                y2=2,
                x=-2,
                y=2,
            ),
        ],
    ),
}

# question shapes rebuild their topic's basics
for _s, _t in (
    ("sq_units", "sq_area"),
    ("sq_perfect", "sq_area"),
    ("sq_oddsum", "sq_grow"),
    ("sq_count", "sq_root"),
    ("sq_multiplier", "sq_root"),
    ("int_missing", "int_diff"),
    ("int_order", "int_add"),
    ("int_div", "int_mul"),
    ("int_pattern", "int_sub"),
    ("co_quadrant", "co_read"),
    ("co_dist", "co_mid"),
    ("co_reflect", "co_plot"),
    ("co_translate", "co_plot"),
    ("sq_end5", "sq_area"),
    ("sq_zeros", "sq_area"),
    ("sq_identity", "sq_area"),
    ("sq_estimate", "sq_root"),
    ("int_bodmas", "int_mul"),
    ("co_area", "co_plot"),
    ("int_tokens", "int_add"),
    ("int_subneg", "int_sub"),
    ("int_negneg", "int_mul"),
    ("sq_gap", "sq_grow"),
    ("sq_border", "sq_grow"),
    ("co_axis", "co_read"),
    ("co_axisdist", "co_read"),
    ("co_end", "co_mid"),
    ("co_diag", "co_mid"),
):
    BASICS[_s] = BASICS[_t]

# Which basic idea a mistake points to (from research on common integer, square and coordinate errors).
DIAGNOSE: dict[str, dict[str, str]] = {
    "int_add": {
        "sign_flip": "the sign after crossing zero",
        "added_sizes": "moving up from a negative",
        "stopped_at_zero": "crossing zero",
    },
    "int_sub": {"no_sign": "numbers below zero", "added": "which way 'down' goes"},
    "int_mul": {"sign_flip": "the sign rule for negatives", "added": "what multiplying means"},
    "int_diff": {"subtracted_sizes": "measuring across zero", "wrong_order": "gaps are distances"},
    "sq_area": {
        "perimeter": "filling vs. going round the edge",
        "doubled": "squaring vs. doubling",
    },
    "sq_root": {"halved": "what a square root undoes"},
    "sq_grow": {"no_corner": "the corner tile", "total": "extra vs. total"},
    "co_read": {
        "swapped": "which number comes first",
        "sign_x": "left is negative",
        "sign_y": "down is negative",
    },
    "co_plot": {
        "swapped": "which number comes first",
        "sign_x": "left is negative",
        "sign_y": "down is negative",
    },
    "co_mid": {"not_halved": "the halving step", "difference": "average vs. difference"},
    "sq_units": {"copied_digit": "squaring the last digit", "doubled": "squaring vs. doubling"},
    "sq_oddsum": {
        "last_term": "how many terms there are",
        "doubled": "squaring vs. doubling",
        "used_last": "counting the odd numbers",
    },
    "sq_perfect": {"near_0": "what a perfect square is", "near_1": "what a perfect square is"},
    "sq_count": {
        "missed_one": "counting both ends",
        "extra_one": "where the range starts and ends",
        "just_root": "where the count starts",
    },
    "sq_multiplier": {
        "one_factor": "pairing every factor",
        "the_square": "one partner per factor",
        "the_number": "the smallest multiplier",
    },
    "int_missing": {
        "wrong_way": "counting across zero",
        "sign_flip": "which way it moved",
        "the_total": "distance vs. position",
    },
    "int_order": {"closest_to_zero": "ordering negative numbers", "biggest": "left is smaller"},
    "int_div": {"sign_flip": "the sign rule for dividing", "subtracted": "what dividing means"},
    "int_pattern": {
        "sign_flip": "the sign when crossing zero",
        "wrong_way": "the direction of the step",
    },
    "co_quadrant": {"swapped": "which number comes first", "sign_x": "left is negative"},
    "co_dist": {"subtracted_sizes": "distance across an axis"},
    "co_reflect": {
        "wrong_axis": "which axis is the mirror",
        "both": "one coordinate flips",
        "unchanged": "what a mirror does",
    },
    "co_translate": {
        "swapped": "which move changes x",
        "sign_x": "left is negative",
        "sign_y": "down is negative",
    },
    "sq_rect2sq": {
        "total": "extra vs. total",
        "rows_only": "rows vs. tiles",
        "short_side": "how long each new row is",
    },
    "sq_grow_to": {
        "side_gap": "tiles vs. side length",
        "squared_gap": "squaring the gap is not the same",
        "target_total": "extra vs. total",
    },
    "sq_nearest": {
        "removed": "adding vs. taking away",
        "the_square": "extra vs. total",
        "the_side": "tiles vs. side length",
    },
    "int_multi": {
        "sign_flip": "the sign at the end",
        "missed_drop": "doing every move",
        "added_drop": "which way 'down' goes",
    },
    "co_rect": {
        "swapped": "which number comes first",
        "opposite": "which corner is missing",
        "sign_x": "left is negative",
    },
    "sq_end5": {
        "forgot_25": "the 25 at the end",
        "t_squared": "t × (t + 1), not t × t",
        "doubled": "squaring vs. doubling",
    },
    "sq_zeros": {"same_zeros": "the zeros double too", "doubled": "squaring vs. doubling"},
    "sq_identity": {
        "no_middle": "the two middle pieces",
        "half_middle": "there are TWO middle pieces",
    },
    "sq_estimate": {
        "the_bigger": "which whole number is smaller",
        "halved": "what a square root undoes",
    },
    "int_bodmas": {
        "left_to_right": "multiply before you add",
        "sign_slip": "the sign of the product",
    },
    "co_area": {
        "perimeter": "area vs. the way round",
        "sign_slip": "length across an axis",
        "added": "area is width × height",
    },
    "int_tokens": {
        "counted_all": "a red and a green cancel out",
        "sign_flip": "which colour is left over",
    },
    "int_subneg": {"took_away": "taking away a negative", "sign_flip": "the sign of the answer"},
    "int_negneg": {"sign_flip": "negative × negative", "added": "what multiplying means"},
    "sq_gap": {
        "the_difference": "numbers BETWEEN, not the gap",
        "one_short": "counting both ends correctly",
    },
    "sq_border": {
        "no_corners": "the four corner tiles",
        "big_square": "the path, not the whole square",
        "one_side": "all four sides",
    },
    "co_axis": {
        "swapped": "which number comes first",
        "sign": "left and down are negative",
        "no_zero": "on an axis, one number is 0",
    },
    "co_axisdist": {
        "other": "distance to the x-axis is the y-number",
        "signed": "distance is never negative",
        "added": "one direction only",
    },
    "co_end": {
        "added": "go the same step again",
        "the_step": "the step is not the point",
        "the_midpoint": "the midpoint is halfway",
    },
    "co_diag": {
        "added": "the straight line is a short cut",
        "no_root": "take the square root at the end",
        "longer_side": "the slanted side is longest",
    },
}
