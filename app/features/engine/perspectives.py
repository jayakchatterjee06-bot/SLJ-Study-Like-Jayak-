"""'Explain it another way': the same idea seen from different sides, each with its own picture.

Every kind of question has a short list of perspectives (a picture, an analogy, a pattern, a way of breaking it apart…).
'Another way' gives the next one the child hasn't seen yet. All numbers come from an EXAMPLE (never the child's own
problem) and every sum is worked out here, so it is always right. With a key, GPT can word a new perspective at runtime
(controller.another_way); these are the engine's own, used offline or when GPT's reply doesn't pass the checks.

Ported from Quest Companion v68.3 (backend/app/perspectives.py).
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from typing import Any

from app.features.engine.concepts import SPECS

View = tuple[str, list[str], dict[str, Any]]  # title, lines, picture


def _m(v: int) -> str:
    return str(v).replace("-", "−")


def _br(v: int) -> str:
    return f"({_m(v)})" if v < 0 else str(v)


def _w(
    concept: str, params: dict[str, Any], kind: str = "square_tiles", mode: str = "play"
) -> dict[str, Any]:
    return {
        "type": kind,
        "mode": mode,
        "reveal": 4 if mode == "static" else 3,
        "params": {"concept": concept, **params},
    }


# ---------------------------------------------------------------- squares
def sq_area(p: dict[str, Any]) -> list[View]:
    n = p["n"]
    N = n * n
    odd = " + ".join(str(2 * i + 1) for i in range(n)) if n <= 7 else f"1 + 3 + 5 + … + {2 * n - 1}"
    return [
        (
            "Rows and columns",
            [
                f"A square **{n} tiles wide** and **{n} tall**.",
                f"Count one row: **{n}** tiles.",
                f"There are **{n}** rows.",
                f"{n} rows × {n} in each row = **{N}**, written {n}².",
            ],
            _w("sq_area", {"n": n}),
        ),
        (
            "Adding the rows",
            [
                f"Add one row at a time: {' + '.join([str(n)] * min(n, 6))}{' + …' if n > 6 else ''}",
                f"That's **{n}** lots of **{n}**.",
                f"{n} lots of {n}: {n} × {n} = **{N}**.",
            ],
            _w("sq_area", {"n": n}),
        ),
        (
            "The odd-number staircase",
            [
                "Each bigger square adds an L-shape: one more row, one more column and the corner.",
                "Those L-shapes are 1, 3, 5, 7 … the odd numbers.",
                f"{odd} makes **{N}**, the same as {n}².",
            ],
            _w("sq_oddsum", {"k": n, "last": 2 * n - 1}),
        ),
        (
            "A floor in square metres",
            [
                f"A square room **{n} m** by **{n} m**, tiled with 1 m by 1 m tiles.",
                f"Tiles needed: {n} × {n} = **{N}**.",
                f"That's why area is in m²: {N} m² means {N} squares of 1 m by 1 m.",
            ],
            _w("sq_area", {"n": n}, mode="static"),
        ),
    ]


def sq_units(p: dict[str, Any]) -> list[View]:
    n = p["n"]
    u = n % 10
    N = n * n
    d = N % 10
    t = n // 10
    pat = [u + 10 * k for k in range(4)]
    return [
        (
            "Only the last digit",
            [
                f"{n} ends in **{u}**.",
                f"Square just that digit: {u} × {u} = **{u * u}**.",
                f"So {n}² ends in **{d}**. (Check: {n}² = {N}.)",
            ],
            _w("sq_units", {"n": n}, mode="static"),
        ),
        (
            "A car's meter",
            [
                "On a car's meter the last wheel only turns because of the last wheel.",
                f"Multiplying works the same way: the units of {n} × {n} only come from {u} × {u}.",
                f"{u} × {u} = {u * u}, so the last wheel shows **{d}**.",
            ],
            _w("sq_units", {"n": n}, mode="static"),
        ),
        (
            "Spot the pattern",
            [
                f"{pat[0]}² = {pat[0] ** 2}",
                f"{pat[1]}² = {pat[1] ** 2}",
                f"{pat[2]}² = {pat[2] ** 2}",
                f"{pat[3]}² = {pat[3] ** 2}",
                f"Every number ending in **{u}** has a square ending in **{d}**.",
            ],
            _w("sq_units", {"n": pat[2] if pat[2] >= 10 else n}, mode="static"),
        ),
        (
            "Break it apart",
            [
                f"{n} = {10 * t} + {u}.",
                f"{n} × {n} = {(10 * t) ** 2} + {2 * 10 * t * u} + {u * u} = {N}  ({10 * t} × {10 * t}, two lots of {10 * t} × {u}, and {u} × {u}).",
                "The first two parts end in **0** (they're multiples of 10).",
                f"Only {u}² = {u * u} reaches the units: so it ends in **{d}**.",
            ],
            _w("sq_units", {"n": n}, mode="static"),
        ),
    ]


def sq_root(p: dict[str, Any]) -> list[View]:
    n, N = p["n"], p["N"]
    return [
        (
            "Undo the square",
            [
                f"Squaring takes a side and gives the tiles: {n} → {N}.",
                f"The square root goes back: from **{N}** tiles to the side.",
                f"Which number times itself is {N}? {n} × {n} = {N}, so the square root of {N} is **{n}**.",
            ],
            _w("sq_root", {"n": n, "N": N}),
        ),
        (
            "Try a side",
            [
                f"Try {n - 1}: {n - 1} × {n - 1} = {(n - 1) ** 2} (not enough).",
                f"Try {n + 1}: {n + 1} × {n + 1} = {(n + 1) ** 2} (too many).",
                f"Try {n}: {n} × {n} = **{N}** exactly. So the square root of {N} is **{n}**.",
            ],
            _w("sq_root", {"n": n, "N": N}),
        ),
        (
            "A box of laddoos",
            [
                f"{N} laddoos packed in a square box, the same number in every row and column.",
                f"Rows × columns = {N}, and rows = columns.",
                f"{n} × {n} = {N}, so there are **{n}** in each row.",
            ],
            _w("sq_root", {"n": n, "N": N}, mode="static"),
        ),
    ]


def sq_perfect(p: dict[str, Any]) -> list[View]:
    a, b, c, r = p["a"], p["b"], p["c"], p["r"]
    sq = r * r
    other = next(x for x in (a, b, c) if x != sq)
    lo = int(other**0.5)
    return [
        (
            "Make a square pile",
            [
                "A perfect square fills a square exactly: no gaps, none spare.",
                f"{sq} tiles: {r} × {r} = {sq}, a full {r} by {r} square. ✓",
                f"{other} tiles: {lo} × {lo} = {lo * lo} leaves **{other - lo * lo}** spare. ✗",
            ],
            _w("sq_perfect", {"a": a, "b": b, "c": c, "r": r}),
        ),
        (
            "Between two squares",
            [
                f"{r - 1}² = {(r - 1) ** 2}, {r}² = {sq}, {r + 1}² = {(r + 1) ** 2}.",
                "Any number strictly between two squares is **not** a square.",
                f"So only **{sq}** can be the square.",
            ],
            _w("sq_count", {"a": max(1, (r - 1) ** 2), "b": (r + 1) ** 2}, mode="static"),
        ),
        (
            "The last-digit test",
            [
                "A square only ever ends in 0, 1, 4, 5, 6 or 9.",
                "A number ending in 2, 3, 7 or 8 can't be a square.",
                "That rules some piles out without any multiplying!",
            ],
            _w("sq_units", {"n": 10 + r % 10 if r % 10 else 12}, mode="static"),
        ),
    ]


def sq_multiplier(p: dict[str, Any]) -> list[View]:
    N, m, s = p["N"], p["m"], p["s"]
    fs, x, d = [], N, 2
    while x > 1:
        while x % d == 0:
            fs.append(d)
            x //= d
        d += 1
    return [
        (
            "Factors in pairs",
            [
                f"{N} = {' × '.join(map(str, fs))}.",
                "In a square every prime factor comes in **pairs**.",
                f"Pair them up: the one with no partner is **{m}**.",
                f"Give it a partner: {N} × {m} = {N * m} = {int((N * m) ** 0.5)}² ✓",
            ],
            _w("sq_multiplier", {"N": N, "m": m, "s": s}),
        ),
        (
            "Make a rectangle square",
            [
                f"{N} tiles as a rectangle can't make a square on its own.",
                "Copy the whole rectangle a few times, side by side.",
                "The fewest copies that make a perfect square is the answer.",
            ],
            _w("sq_multiplier", {"N": N, "m": m, "s": s}, mode="static"),
        ),
    ]


def sq_count(p: dict[str, Any]) -> list[View]:
    a, b = p["a"], p["b"]
    first, last = math.isqrt(max(a, 1) - 1) + 1, math.isqrt(b)
    n = max(0, last - first + 1)
    return [
        (
            "Count the sides",
            [
                f"First square from {a}: {first}² = {first * first}.",
                f"Last square up to {b}: {last}² = {last * last}.",
                f"The sides go {first}, …, {last}: that's **{n}** numbers, so **{n}** squares.",
            ],
            _w("sq_count", {"a": a, "b": b}),
        ),
        (
            "Squares on a line",
            [
                "Mark 1, 4, 9, 16 … on a number line.",
                f"Put a box from {a} to {b}.",
                f"Count the marks inside the box: **{n}**.",
            ],
            _w("sq_count", {"a": a, "b": b}, mode="static"),
        ),
    ]


def sq_oddsum(p: dict[str, Any]) -> list[View]:
    k = p["k"]
    return [
        (
            "The L-shapes",
            [
                "1 + 3 + 5 + … adds L-shapes onto a square.",
                f"{k} odd numbers make a {k} by {k} square.",
                f"So the sum is {k}² = **{k * k}**.",
            ],
            _w("sq_oddsum", {"k": k, "last": 2 * k - 1}),
        )
    ]


# ---------------------------------------------------------------- integers
def int_add(p: dict[str, Any]) -> list[View]:
    a, b = p["a"], p["b"]
    s = a + b
    step = "up" if b > 0 else "down"
    return [
        (
            "Hops on a number line",
            [
                f"Start at **{_m(a)}**.",
                f"Adding {_br(b)} means **{abs(b)} steps {step}**.",
                f"You land on **{_m(s)}**: {_m(a)} + {_br(b)} = {_m(s)}.",
            ],
            _w("int_add", {"a": a, "b": b}, kind="number_line"),
        ),
        (
            "Money owed and earned",
            [
                f"You owe ₹{abs(a)} (that's {_m(a)})." if a < 0 else f"You have ₹{a}.",
                f"Then you {'earn' if b > 0 else 'spend'} ₹{abs(b)}.",
                f"Now you {'have' if s >= 0 else 'owe'} ₹{abs(s)}: **{_m(s)}**.",
            ],
            _w("int_add", {"a": a, "b": b}, kind="number_line", mode="static"),
        ),
        (
            "A thermometer",
            [
                f"It's {_m(a)} °C.",
                f"The temperature {'rises' if b > 0 else 'falls'} by {abs(b)} °C.",
                f"Now it's **{_m(s)} °C**.",
            ],
            _w("int_add", {"a": a, "b": b}, kind="number_line", mode="static"),
        ),
    ]


def int_sub(p: dict[str, Any]) -> list[View]:
    a, b = p["a"], p["b"]
    s = a - b
    return [
        (
            "Hops down the line",
            [
                f"Start at **{_m(a)}**.",
                f"Taking away {b} means **{b} steps down**.",
                f"You land on **{_m(s)}**: {_m(a)} − {b} = {_m(s)}.",
            ],
            _w("int_sub", {"a": a, "b": b}, kind="number_line"),
        ),
        (
            "A lift going down",
            [
                f"The lift is on floor {_m(a)}.",
                f"It goes down {b} floors.",
                f"Now it's on floor **{_m(s)}**{' (a basement)' if s < 0 else ''}.",
            ],
            _w("int_sub", {"a": a, "b": b}, kind="number_line", mode="static"),
        ),
    ]


def int_mul(p: dict[str, Any]) -> list[View]:
    a, b = p["a"], p["b"]
    s = a * b
    return [
        (
            "Repeated hops",
            [
                f"{_br(a)} × {b} means **{b} hops of {_m(a)}**.",
                " + ".join([_br(a)] * min(b, 6)) + (" + …" if b > 6 else "") + f" = {_m(s)}",
                f"So {_br(a)} × {b} = **{_m(s)}**.",
            ],
            _w("int_mul", {"a": a, "b": b}, kind="number_line"),
        ),
        (
            "A tank losing water",
            [
                f"A tank changes by {_m(a)} litres every minute.",
                f"After {b} minutes: {b} × {_br(a)} = **{_m(s)}** litres.",
                "Negative × positive = negative: it keeps going down.",
            ],
            _w("int_mul", {"a": a, "b": b}, kind="number_line", mode="static"),
        ),
    ]


def int_diff(p: dict[str, Any]) -> list[View]:
    a, b = p["a"], p["b"]
    return [
        (
            "Two hops via zero",
            [
                f"From {_m(a)} up to 0: **{abs(a)}** steps.",
                f"From 0 up to {b}: **{b}** steps.",
                f"Total: {abs(a)} + {b} = **{abs(a) + b}**.",
            ],
            _w("int_diff", {"a": a, "b": b}, kind="number_line"),
        ),
        (
            "Subtract the lower",
            [
                f"Higher − lower = {b} − {_br(a)}.",
                f"Taking away a negative adds: {b} + {abs(a)} = **{b - a}**.",
            ],
            _w("int_diff", {"a": a, "b": b}, kind="number_line", mode="static"),
        ),
    ]


# ---------------------------------------------------------------- coordinates
def co_read(p: dict[str, Any], concept: str = "co_read") -> list[View]:
    x, y = p["x"], p["y"]
    return [
        (
            "Walk, then climb",
            [
                "Start at the centre (0, 0).",
                f"Walk **{abs(x)} {'right' if x >= 0 else 'left'}**: x = {_m(x)}.",
                f"Then **{abs(y)} {'up' if y >= 0 else 'down'}**: y = {_m(y)}.",
                f"The point is **({_m(x)}, {_m(y)})**.",
            ],
            _w(concept, {"x": x, "y": y}, kind="coord_grid"),
        ),
        (
            "A city map",
            [
                "The map has two main roads crossing at (0, 0).",
                "First say how far along the east-west road (x),",
                "then how far along the north-south road (y).",
                f"({_m(x)}, {_m(y)}): along first, then up or down.",
            ],
            _w(concept, {"x": x, "y": y}, kind="coord_grid", mode="static"),
        ),
    ]


def co_mid(p: dict[str, Any]) -> list[View]:
    x1, y1, x2, y2 = p["x1"], p["y1"], p["x2"], p["y2"]
    mx, my = (x1 + x2) // 2, (y1 + y2) // 2
    return [
        (
            "Average each one",
            [
                f"Add the x's and halve: ({_m(x1)} + {_br(x2)}) ÷ 2 = {_m(x1 + x2)} ÷ 2 = **{_m(mx)}**.",
                f"Add the y's and halve: ({_m(y1)} + {_br(y2)}) ÷ 2 = {_m(y1 + y2)} ÷ 2 = **{_m(my)}**.",
                f"Midpoint: **({_m(mx)}, {_m(my)})**.",
            ],
            _w(
                "co_mid",
                {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "x": mx, "y": my},
                kind="coord_grid",
            ),
        ),
        (
            "Halfway along a rope",
            [
                f"Tie a rope from ({_m(x1)}, {_m(y1)}) to ({_m(x2)}, {_m(y2)}).",
                "Fold it in half: the fold is the midpoint.",
                f"It's halfway across ({_m(mx)}) and halfway up ({_m(my)}).",
            ],
            _w(
                "co_mid",
                {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "x": mx, "y": my},
                kind="coord_grid",
                mode="static",
            ),
        ),
    ]


BUILDERS: dict[str, Callable[[dict[str, Any]], list[View]]] = {
    "sq_area": sq_area,
    "sq_units": sq_units,
    "sq_root": sq_root,
    "sq_perfect": sq_perfect,
    "sq_multiplier": sq_multiplier,
    "sq_count": sq_count,
    "sq_oddsum": sq_oddsum,
    "int_add": int_add,
    "int_sub": int_sub,
    "int_mul": int_mul,
    "int_diff": int_diff,
    "co_read": co_read,
    "co_plot": lambda p: co_read(p, "co_plot"),
    "co_mid": co_mid,
}


def has(cid: str) -> bool:
    return cid in BUILDERS


def titles(cid: str) -> list[str]:
    if cid not in BUILDERS:
        return []
    return [t for t, _, _ in BUILDERS[cid](SPECS[cid].pick(2, random.Random(0)))]


def next_one(cid: str, example: dict[str, Any], used: list[str]) -> dict[str, Any] | None:
    """The first perspective not used yet (then round again), worked on the example's numbers."""
    if cid not in BUILDERS:
        return None
    ps = BUILDERS[cid](example)
    fresh = [x for x in ps if x[0] not in used] or ps
    title, lines, widget = fresh[0]
    return {"title": title, "lines": lines, "widget": widget, "all": [t for t, _, _ in ps]}
