"""Worked examples on demand: "a small square 3 x 3, explain by addition".

The AI (or, offline, a simple reader) decides WHAT the child wants: which numbers, which method.
This module decides the MATHS: it turns the request into valid numbers for the topic, makes sure the
example is not the child's own problem (so it never gives the answer away), and writes the board lines.
Every number on the board is computed here, never by the AI.

Ported from Quest Companion v68.3 (backend/app/examples.py).
"""

from __future__ import annotations

import math
import random
import re
from collections.abc import Callable
from typing import Any

from app.features.engine import content, practice
from app.features.engine.concepts import CHALLENGES, SPECS, all_facts, from_numbers
from app.features.engine.generator import fill

WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}
METHODS = {
    "addition": r"addition|adding|add\b|plus|repeated addition|sum",
    "multiplication": r"multiplication|multiply|multiplying|times",
    "number_line": r"number ?line|jumps?|steps on the line",
    "picture": r"picture|draw|grid|tiles?|dots?|rows?",
    "subtraction": r"subtraction|subtract|minus|take away",
}


def numbers_in(text: str) -> list[int]:
    t = text.lower().replace("−", "-")
    t = re.sub(r"\b(" + "|".join(WORDS) + r")\b", lambda m: str(WORDS[m.group(1)]), t)
    t = re.sub(r"(\d)\s*[x×*]\s*(\d)", r"\1 by \2", t)  # "3x3", "3 X 3"
    t = re.sub(r"(?<![\w)])minus\s+(\d)", r"-\1", t)
    return [int(n) for n in re.findall(r"(?<![\w.])-?\d+", t)][:4]


def method_in(text: str) -> str | None:
    for name, rx in METHODS.items():
        if re.search(rf"\b({rx})", text, re.I):
            return name
    return None


def size_in(text: str) -> str | None:
    if re.search(r"\b(small|smaller|tiny|little|easy|easier|simple)\b", text, re.I):
        return "small"
    if re.search(r"\b(big|bigger|large|larger|huge|hard|harder)\b", text, re.I):
        return "big"
    return None


def _from_numbers(cid: str, nums: list[int]) -> dict[str, Any] | None:
    """Map the numbers the child said onto the topic, or None if they don't fit."""
    n = [x for x in nums]
    if cid in CHALLENGES:
        return from_numbers(cid, nums)
    try:
        if cid == "sq_area" and n:
            k = abs(n[0])
            return {"n": k} if 2 <= k <= 20 else None
        if cid == "sq_root" and n:
            k = abs(n[0])
            r = int(round(k**0.5))
            if r * r == k and 2 <= r <= 20:
                return {"n": r, "N": k}
            return {"n": k, "N": k * k} if 2 <= k <= 20 else None
        if cid == "sq_grow" and n:
            k = abs(n[0])
            return {"n": k, "n1": k + 1} if 2 <= k <= 15 else None
        if cid in ("int_add", "int_diff") and len(n) >= 2:
            a, b = -abs(n[0]), abs(n[1])
            return {"a": a, "b": b} if a and b and abs(a) <= 30 and b <= 40 else None
        if cid == "int_sub" and len(n) >= 2:
            a, b = abs(n[0]), abs(n[1])
            return {"a": a, "b": b} if b > a and b <= 30 else None
        if cid == "int_mul" and len(n) >= 2:
            a, b = -abs(n[0]), abs(n[1])
            return {"a": a, "b": b} if a and 1 <= b <= 10 and abs(a) <= 12 else None
        if cid in ("co_read", "co_plot") and len(n) >= 2:
            x, y = n[0], n[1]
            return {"x": x, "y": y} if abs(x) <= 6 and abs(y) <= 6 else None
        if cid == "co_mid" and len(n) >= 4:
            x1, y1, x2, y2 = n[:4]
            if (x1 + x2) % 2 or (y1 + y2) % 2 or max(map(abs, n[:4])) > 6:
                return None
            return {
                "x1": x1,
                "y1": y1,
                "x2": x2,
                "y2": y2,
                "x": (x1 + x2) // 2,
                "y": (y1 + y2) // 2,
            }
    except (TypeError, ValueError):
        return None
    return None


COLOURS = {
    "green": "#16a34a",
    "blue": "#2563eb",
    "red": "#dc2626",
    "orange": "#ea580c",
    "yellow": "#ca8a04",
    "purple": "#7c3aed",
    "pink": "#db2777",
    "teal": "#0d9488",
    "brown": "#92400e",
    "black": "#1f2937",
    "grey": "#6b7280",
    "gray": "#6b7280",
}
THEMES = {
    "football": "football",
    "soccer": "football",
    "cricket": "cricket",
    "space": "space",
    "rocket": "space",
    "music": "music",
    "movie": "movies",
    "film": "movies",
    "game": "gaming",
    "gaming": "gaming",
    "art": "art",
    "cook": "cooking",
    "food": "cooking",
    "animal": "animals",
    "wildlife": "animals",
}


def colour_in(text: str) -> str | None:
    m = re.search(r"\b(" + "|".join(COLOURS) + r")\b", text.lower())
    return m.group(1) if m else None


def theme_in(text: str) -> str | None:
    low = re.sub(r"\bfoot ?ball?\b", "football", text.lower())
    m = re.search(r"\b(" + "|".join(THEMES) + r")s?\b", low)
    return THEMES[m.group(1)] if m else None


def build(
    cid: str,
    current: dict[str, Any],
    rng: random.Random,
    nums: list[int] | None = None,
    method: str | None = None,
    size: str | None = None,
    protect: bool = True,
    slow: bool = False,
    keep: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """keep = redraw this same example (e.g. 'I don't get it' while it is showing); slow = tinier steps.

    Returns {params, lines, note, method}. protect=True: never the child's own unsolved problem."""
    if keep:
        f = all_facts(cid, keep)
        return {
            "params": keep,
            "lines": _lines(cid, keep, f, method, slow),
            "note": "",
            "method": method or "steps",
            "answer": f["answer"],
        }
    spec = SPECS[cid]
    params, note = (_from_numbers(cid, nums) if nums else None), ""
    if nums and params is None:
        note = "Those numbers don't fit this topic, so here's a similar one."
    same = params is not None and protect and spec.answer(params) == spec.answer(current)
    if same:
        note = "That's your own problem, so I'll keep its answer for you to find. Here's one just like it."
    if params is None or same:
        sp = 3 if size == "big" else 1
        for _ in range(40):
            params = _small(cid, rng) if size != "big" else None
            params = params or spec.pick(sp, rng)
            if spec.answer(params) != spec.answer(current):
                break
    assert params is not None  # the loop above always picks one
    f = all_facts(cid, params)
    return {
        "params": params,
        "lines": _lines(cid, params, f, method, slow),
        "note": note,
        "method": method or "steps",
        "answer": f["answer"],
    }


def _small(cid: str, rng: random.Random) -> dict[str, Any] | None:
    """Really small numbers for a first example (a 3 by 3 square, not 7 by 7)."""
    k = rng.randint(2, 5)
    small = {
        "sq_area": {"n": k},
        "sq_root": {"n": k, "N": k * k},
        "sq_grow": {"n": min(k, 4), "n1": min(k, 4) + 1},
    }
    return small.get(cid)


def _lines(
    cid: str, p: dict[str, Any], f: dict[str, str], method: str | None, slow: bool = False
) -> list[str]:
    """The worked-example lines for one kind of question (other numbers), in the method asked for (addition, slow, etc.)."""

    def plus(v: int, k: int) -> str:
        return " + ".join([str(v)] * k)

    if cid == "sq_area" and (slow or method == "addition") and p["n"] <= 6:
        n = p["n"]  # running total, one row at a time
        rows = [f"Row 1: **{n}** tiles"] + [
            f"Row {i}: {n * (i - 1)} + {n} = **{n * i}** tiles" for i in range(2, n + 1)
        ]
        return rows + [f"{n} rows of {n} = **{n * n}**. That's why {n} × {n} = {n}² = {n * n}"]
    if cid == "sq_area":
        n, t = p["n"], p["n"] ** 2
        if method == "addition" or method == "picture" or method is None:
            return [
                f"Make **{n} rows**, with **{n} tiles** in each row",
                f"Add the rows: {plus(n, n)} = **{t}**",
                f"So {n}² = {n} × {n} = **{t}** tiles",
            ]
        return [f"{n}² means {n} × {n}", f"{n} × {n} = **{t}**", f"So {n} squared is **{t}**"]
    if cid == "sq_root":
        n, N = p["n"], p["N"]
        if method == "addition":
            return [
                f"We need a square made of **{N}** tiles",
                f"Try {n} rows of {n}: {plus(n, n)} = {N} ✓",
                f"So the side is **{n}**, because {n} × {n} = {N}",
            ]
    if cid == "sq_grow" and method == "addition":
        n = p["n"]
        return [
            f"A {n} by {n} square grows to {n + 1} by {n + 1}",
            f"New tiles: one row of **{n}** + one column of **{n}** + **1** corner",
            f"{n} + {n} + 1 = **{2 * n + 1}** new tiles",
        ]
    if cid == "int_mul" and method in ("addition", None):
        a, b = p["a"], p["b"]
        return [
            f"({a}) × {b} means **{b} lots of {a}**",
            f"Add them: {f['repeat']}",
            f"So ({a}) × {b} = **{a * b}**",
        ]
    if cid == "int_add" and method == "addition":
        a, b = p["a"], p["b"]
        if b <= abs(a):
            return [
                f"Start at **{a}**",
                f"Move **{b}** steps up",
                f"You land on **{a + b}**" + (" (still below 0)" if a + b < 0 else ""),
            ]
        return [
            f"Start at **{a}**",
            f"Add **{abs(a)}** to reach 0: {a} + {abs(a)} = 0",
            f"Then add the rest, {b - abs(a)}: 0 + {b - abs(a)} = **{a + b}**",
        ]
    return [x for x in (fill(s, f) for s in content.concept(cid)["steps"]) if x.strip()]


def build_up(
    cid: str,
    current: dict[str, Any],
    target: int | None = None,
    unit: str = "tiles",
    slow: bool = False,
) -> dict[str, Any] | None:
    """Teach the idea by growing it: 2 x 2, then 3 x 3, then 4 x 4, see the pattern, then the child's own problem.
    Each board line comes with the picture to show at that moment ("frames"). Sizes equal to the child's own
    unsolved problem are skipped, so the build-up never gives their answer away."""
    if cid not in ("sq_area", "sq_root", "sq_grow"):
        return None
    own = current.get("n")
    top = max(3, min(target or 4, 6))
    sizes = [k for k in range(2, 8) if k != own]
    sizes = [k for k in sizes if k <= top] or sizes[:2]
    if len(sizes) < 2:
        sizes = [k for k in range(2, 8) if k != own][:2]
    sizes = sizes[:4]
    lines: list[str] = []
    frames: list[dict[str, Any]] = []
    if (
        cid == "sq_area" and slow
    ):  # "I don't get it": count row by row, two small squares, then the pattern
        for k in sizes[:2]:
            lines.append(f"A **{k} by {k}** square: {k} rows, {k} {unit} in each row")
            frames.append({"n": k})
            total = 0
            for r in range(1, k + 1):
                lines.append(
                    f"Row {r}: " + (f"**{k}**" if r == 1 else f"{total} + {k} = **{total + k}**")
                )
                total += k
                frames.append({"n": k})
        lines.append(f"Each time: **rows × {unit} in a row**. That is n × n, called n²")
        frames.append({"n": sizes[1] if len(sizes) > 1 else sizes[0]})
        if own:
            lines.append(
                f"Your square: **{own} rows** of **{own}**. Count it the same way. What do you get?"
            )
            frames.append({"n": own, "_own": True})
        return {"lines": lines, "frames": frames, "params": frames[0]}
    if cid == "sq_area":
        for i, k in enumerate(sizes):
            if i == 0:
                lines += [
                    f"Start tiny: **{k} rows**, with **{k}** {unit} in each row",
                    f"Add the rows: {' + '.join([str(k)] * k)} = **{k * k}**. So {k} × {k} = {k * k}",
                ]
                frames += [{"n": k}, {"n": k}]
            else:
                lines.append(
                    f"One size up, **{k} by {k}**: {' + '.join([str(k)] * k)} = **{k * k}**"
                )
                frames.append({"n": k})
        lines.append("See the pattern? **n rows** of **n** = n + n + … = n × n = **n²**")
        frames.append({"n": sizes[-1]})
        if own:
            lines.append(
                f"Your square: **{own} rows** of **{own}**. Add {own} lots of {own}, or do {own} × {own}. What do you get?"
            )
            frames.append({"n": own, "_own": True})
    elif cid == "sq_root":
        for k in sizes:
            lines.append(
                f"**{k * k}** {unit} make a square with **{k}** on each side, because {k} × {k} = {k * k}"
            )
            frames.append({"n": k, "N": k * k})
        lines.append("So to undo a square, ask: **which number times itself** makes it?")
        frames.append({"n": sizes[-1], "N": sizes[-1] ** 2})
        if own:
            lines.append(
                f"Your square has **{current['N']}** {unit}. Which number times itself gives {current['N']}?"
            )
            frames.append({"n": own, "N": current["N"], "_own": True})
    else:  # sq_grow
        for k in sizes[:3]:
            lines.append(
                f"**{k} by {k} → {k + 1} by {k + 1}**: add a row of {k}, a column of {k}, and 1 corner = **{2 * k + 1}**"
            )
            frames.append({"n": k, "n1": k + 1})
        lines.append("Pattern: growing by one always adds **n + n + 1** new " + unit)
        frames.append({"n": sizes[min(2, len(sizes) - 1)], "n1": sizes[min(2, len(sizes) - 1)] + 1})
        if own:
            lines.append(
                f"Your square: **{own} by {own} → {own + 1} by {own + 1}**. How many new {unit}?"
            )
            frames.append({"n": own, "n1": own + 1, "_own": True})
    return {"lines": lines, "frames": frames, "params": frames[0]}


# ---------- "I can't understand": the same idea, made tiny, for every topic ----------
# Each topic: two tiny examples (each a few board lines with its picture), the pattern in one line, then the
# child's own problem as a question. Tiny examples that share the child's answer are skipped automatically.
def _int_add(a: int, b: int) -> list[str]:
    up, rest = abs(a), b - abs(a)
    return [
        f"Tiny one: **{a} + {b}**. Start at **{a}**",
        f"Climb **{up}** steps up to reach **0**",
        f"{rest} more step{'s' if rest != 1 else ''} up → **{a + b}**. So {a} + {b} = {a + b}",
    ]


def _int_sub(a: int, b: int) -> list[str]:
    return [
        f"Tiny one: **{a} − {b}**. Start at **{a}**",
        f"Go down **{a}** steps to reach **0**",
        f"Keep going down **{b - a}** more → **{a - b}**. So {a} − {b} = {a - b}",
    ]


def _int_diff(a: int, b: int) -> list[str]:
    return [
        f"Tiny one: the gap from **{a}** to **{b}**",
        f"From {a} up to 0: **{abs(a)}** step{'s' if abs(a) != 1 else ''}",
        f"From 0 up to {b}: **{b}** steps. Gap = {abs(a)} + {b} = **{b - a}**",
    ]


def _int_mul(a: int, b: int) -> list[str]:
    return [
        f"Tiny one: **({a}) × {b}** means {b} drops of {abs(a)}",
        f"{' + '.join(f'({a})' for _ in range(b))} = **{a * b}**",
        f"So ({a}) × {b} = **{a * b}**: a negative, because every step goes down",
    ]


def _co_read(x: int, y: int) -> list[str]:
    return [
        f"Tiny one: a point **{abs(x)} {'right' if x > 0 else 'left'}** of the centre",
        f"…and **{abs(y)} {'up' if y > 0 else 'down'}**",
        f"Across first, then up or down: **({x}, {y})**",
    ]


def _co_mid(x1: int, y1: int, x2: int, y2: int) -> list[str]:
    return [
        f"Tiny one: halfway between **({x1}, {y1})** and **({x2}, {y2})**",
        f"Halfway across: ({x1} + {x2}) ÷ 2 = **{(x1 + x2) // 2}**",
        f"Halfway up: ({y1} + {y2}) ÷ 2 = **{(y1 + y2) // 2}**. Midpoint **({(x1 + x2) // 2}, {(y1 + y2) // 2})**",
    ]


def _rect2sq(r: int, c: int) -> list[str]:
    return [
        f"Tiny one: **{r} rows of {c}** → a {c} by {c} square",
        f"The square needs {c} × {c} = **{c * c}**; you have {r} × {c} = **{r * c}**",
        f"Add {c * c} − {r * c} = **{c * c - r * c}** ({c - r} more row{'s' if c - r != 1 else ''} of {c})",
    ]


def _grow_to(n: int, m: int) -> list[str]:
    return [
        f"Tiny one: a **{n} by {n}** square grows to side √{m * m}",
        f"√{m * m} = {m}, so the new square has {m} × {m} = **{m * m}**",
        f"You have {n} × {n} = {n * n}. Add {m * m} − {n * n} = **{m * m - n * n}**",
    ]


def _nearest(N: int, lo: int) -> list[str]:
    hi = lo + 1
    return [
        f"Tiny one: **{N}** tiles",
        f"{lo} × {lo} = {lo * lo} is too small; {hi} × {hi} = **{hi * hi}** holds all {N}",
        f"Add {hi * hi} − {N} = **{hi * hi - N}**",
    ]


def _multi(a: int, b: int, c: int) -> list[str]:
    return [
        f"Tiny one: start at **{a}**, up {b}, down {c}",
        f"Up {b}: {a} + {b} = **{a + b}**",
        f"Down {c}: {a + b} − {c} = **{a + b - c}**",
    ]


def _rect_corner(x1: int, y1: int, x2: int, y2: int) -> list[str]:
    return [
        f"Tiny one: corners ({x1}, {y1}), ({x2}, {y1}), ({x2}, {y2})",
        f"The missing corner is straight above or below ({x1}, {y1}): x = **{x1}**",
        f"It is level with ({x2}, {y2}): y = **{y2}**. So it is **({x1}, {y2})**",
    ]


def _isq(n: int) -> int:
    return math.isqrt(n)


TINY: dict[
    str,
    tuple[
        list[dict[str, Any]],
        Callable[[dict[str, Any]], list[str]],
        str,
        Callable[[dict[str, Any]], str],
    ],
] = {
    "sq_units": (
        [{"n": 13}, {"n": 22}, {"n": 17}],
        lambda p: [
            f"Tiny one: the last digit of **{p['n']}²**",
            f"{p['n']} ends in {p['n'] % 10}: {p['n'] % 10} × {p['n'] % 10} = {(p['n'] % 10) ** 2}",
            f"So {p['n']}² ends in **{p['n'] ** 2 % 10}** ({p['n']}² = {p['n'] ** 2} ✓)",
        ],
        "Pattern: **square the last digit**; its last digit is the answer",
        lambda c: (
            f"Your turn: {c['n']} ends in {c['n'] % 10}. Square that digit. What is the last digit?"
        ),
    ),
    "sq_oddsum": (
        [{"k": 3, "last": 5}, {"k": 4, "last": 7}, {"k": 2, "last": 3}],
        lambda p: [
            f"Tiny one: 1 + … + {p['last']}",
            f"That's **{p['k']}** odd numbers: {' + '.join(str(2 * i + 1) for i in range(p['k']))} = {p['k'] ** 2}",
            f"{p['k']} odd numbers make a {p['k']} by {p['k']} square: **{p['k'] ** 2}**",
        ],
        "Pattern: n odd numbers add up to **n × n**",
        lambda c: f"Your turn: how many odd numbers from 1 to {c['last']}? Then square that count.",
    ),
    "sq_perfect": (
        [
            {"a": 20, "b": 25, "c": 30, "r": 5},
            {"a": 35, "b": 36, "c": 40, "r": 6},
            {"a": 8, "b": 9, "c": 10, "r": 3},
        ],
        lambda p: [
            f"Tiny one: which of {p['a']}, {p['b']}, {p['c']} is a square?",
            f"{p['r']} × {p['r']} = **{p['r'] ** 2}**",
            f"The others sit between squares, so **{p['r'] ** 2}** is the perfect square",
        ],
        "Pattern: a perfect square is exactly **n × n**; compare with the squares nearby",
        lambda c: f"Your turn: {c['a']}, {c['b']} or {c['c']}? Find the squares near them.",
    ),
    "sq_count": (
        [{"a": 1, "b": 20}, {"a": 1, "b": 30}, {"a": 10, "b": 40}],
        lambda p: [
            f"Tiny one: squares from {p['a']} to {p['b']}",
            "List them: "
            + ", ".join(str(k * k) for k in range(_isq(p["a"] - 1) + 1, _isq(p["b"]) + 1)),
            f"That's **{_isq(p['b']) - _isq(p['a'] - 1)}** squares (count the sides)",
        ],
        "Pattern: count the **sides** from the first square to the last",
        lambda c: (
            f"Your turn: first square from {c['a']}? Last one up to {c['b']}? Count the sides between."
        ),
    ),
    "sq_multiplier": (
        [{"N": 12, "m": 3, "s": 2}, {"N": 8, "m": 2, "s": 2}, {"N": 20, "m": 5, "s": 2}],
        lambda p: [
            f"Tiny one: make **{p['N']}** a square",
            f"{p['N']} = {p['s']} × {p['s']} × {p['m']}: the {p['m']} has no partner",
            f"× {p['m']}: {p['N']} × {p['m']} = {p['N'] * p['m']} = {p['s'] * p['m']}², so multiply by **{p['m']}**",
        ],
        "Pattern: give every **lonely prime factor** one partner",
        lambda c: f"Your turn: break {c['N']} into prime factors and find the lonely ones.",
    ),
    "int_missing": (
        [{"a": -2, "m": 5, "c": 3}, {"a": -3, "m": 4, "c": 1}, {"a": -1, "m": 6, "c": 5}],
        lambda p: [
            f"Tiny one: **{p['a']} + ? = {p['c']}**",
            f"{p['a']} to 0: {abs(p['a'])} steps; 0 to {p['c']}: {p['c']} steps",
            f"? = {abs(p['a'])} + {p['c']} = **{p['m']}**",
        ],
        "Pattern: the missing number = **steps from start to end**",
        lambda c: f"Your turn: count the steps from {c['a']} to {c['c']}.",
    ),
    "int_order": (
        [
            {"n1": -2, "n2": 3, "n3": -5, "n4": 1},
            {"n1": -1, "n2": -4, "n3": 2, "n4": 0},
            {"n1": 4, "n2": -3, "n3": -6, "n4": 2},
        ],
        lambda p: [
            f"Tiny one: lowest of {p['n1']}, {p['n2']}, {p['n3']}, {p['n4']}",
            "In order: " + ", ".join(map(str, sorted((p["n1"], p["n2"], p["n3"], p["n4"])))),
            f"Furthest left: **{min(p['n1'], p['n2'], p['n3'], p['n4'])}**",
        ],
        "Pattern: further **left** on the line = smaller",
        lambda c: (
            f"Your turn: put {c['n1']}, {c['n2']}, {c['n3']}, {c['n4']} on the line. Which is furthest left?"
        ),
    ),
    "int_div": (
        [{"N": -6, "b": 2, "q": -3}, {"N": -8, "b": 4, "q": -2}, {"N": -10, "b": 2, "q": -5}],
        lambda p: [
            f"Tiny one: **{p['N']} ÷ {p['b']}**",
            f"Size: {abs(p['N'])} ÷ {p['b']} = {abs(p['q'])}",
            f"Negative ÷ positive = negative: **{p['q']}** (check: {p['q']} × {p['b']} = {p['N']})",
        ],
        "Pattern: **size first, then the sign** (negative ÷ positive = negative)",
        lambda c: f"Your turn: {c['N']} ÷ {c['b']}. Size first, then the sign.",
    ),
    "int_pattern": (
        [
            {"t1": 4, "t2": 2, "t3": 0, "t4": -2, "d": -2},
            {"t1": -5, "t2": -2, "t3": 1, "t4": 4, "d": 3},
            {"t1": 6, "t2": 3, "t3": 0, "t4": -3, "d": -3},
        ],
        lambda p: [
            f"Tiny one: {p['t1']}, {p['t2']}, {p['t3']}, {p['t4']}, ?",
            f"Step: {p['t2']} − ({p['t1']}) = {p['d']}",
            f"Next: {p['t4']} + ({p['d']}) = **{p['t4'] + p['d']}**",
        ],
        "Pattern: find the **step**, then take it once more",
        lambda c: (
            f"Your turn: what is the step from {c['t1']} to {c['t2']}? Take it once more from {c['t4']}."
        ),
    ),
    "co_quadrant": (
        [{"x": 2, "y": 3}, {"x": -2, "y": 1}, {"x": -1, "y": -3}],
        lambda p: [
            f"Tiny one: ({p['x']}, {p['y']})",
            f"x is {'right' if p['x'] > 0 else 'left'}, y is {'up' if p['y'] > 0 else 'down'}",
            f"So quadrant **{1 if p['x'] > 0 and p['y'] > 0 else 2 if p['x'] < 0 < p['y'] else 3 if p['x'] < 0 else 4}**",
        ],
        "Pattern: I (+,+), II (−,+), III (−,−), IV (+,−), anticlockwise",
        lambda c: f"Your turn: is x = {c['x']} left or right? Is y = {c['y']} up or down?",
    ),
    "co_dist": (
        [
            {"x1": 0, "y1": -1, "x2": 0, "y2": 2},
            {"x1": -2, "y1": 1, "x2": 3, "y2": 1},
            {"x1": 1, "y1": -3, "x2": 1, "y2": 1},
        ],
        lambda p: [
            f"Tiny one: ({p['x1']}, {p['y1']}) to ({p['x2']}, {p['y2']})",
            "They share an "
            + ("x" if p["x1"] == p["x2"] else "y")
            + ": count along the other number",
            f"Distance: **{abs(p['x2'] - p['x1']) + abs(p['y2'] - p['y1'])}** squares",
        ],
        "Pattern: same x (or y)? count the gap in the other, **across 0**",
        lambda c: (
            f"Your turn: ({c['x1']}, {c['y1']}) and ({c['x2']}, {c['y2']}). Which number matches? Count the other."
        ),
    ),
    "co_reflect": (
        [
            {"px": 2, "py": 1, "axis": "x", "x": 2, "y": -1},
            {"px": 3, "py": 2, "axis": "y", "x": -3, "y": 2},
            {"px": -1, "py": 3, "axis": "x", "x": -1, "y": -3},
        ],
        lambda p: [
            f"Tiny one: ({p['px']}, {p['py']}) in the {p['axis']}-axis",
            f"{'x' if p['axis'] == 'x' else 'y'} stays; the other flips sign",
            f"Image: **({p['x']}, {p['y']})**",
        ],
        "Pattern: a mirror **keeps one** coordinate and **flips** the other",
        lambda c: f"Your turn: in the {c['axis']}-axis, which number stays? Which flips?",
    ),
    "co_translate": (
        [
            {
                "x0": 0,
                "y0": 0,
                "dx": 2,
                "dy": 1,
                "xdir": "right",
                "ydir": "up",
                "x": 2,
                "y": 1,
                "sx": 1,
                "sy": 1,
            },
            {
                "x0": 1,
                "y0": 1,
                "dx": 3,
                "dy": 2,
                "xdir": "left",
                "ydir": "down",
                "x": -2,
                "y": -1,
                "sx": -1,
                "sy": -1,
            },
            {
                "x0": -1,
                "y0": 2,
                "dx": 2,
                "dy": 3,
                "xdir": "right",
                "ydir": "down",
                "x": 1,
                "y": -1,
                "sx": 1,
                "sy": -1,
            },
        ],
        lambda p: [
            f"Tiny one: ({p['x0']}, {p['y0']}), {p['dx']} {p['xdir']}, {p['dy']} {p['ydir']}",
            f"x: {p['x0']} {'+' if p['sx'] > 0 else '−'} {p['dx']} = {p['x']}; y: {p['y0']} {'+' if p['sy'] > 0 else '−'} {p['dy']} = {p['y']}",
            f"New point **({p['x']}, {p['y']})**",
        ],
        "Pattern: right/left changes **x**, up/down changes **y**",
        lambda c: f"Your turn: x first ({c['dx']} {c['xdir']}), then y ({c['dy']} {c['ydir']}).",
    ),
    "sq_rect2sq": (
        [{"r": 2, "c": 3}, {"r": 1, "c": 3}, {"r": 3, "c": 4}],
        lambda p: _rect2sq(p["r"], p["c"]),
        "Pattern: tiles to add = **big square − rectangle**",
        lambda c: (
            f"Your turn: **{c['r']} rows of {c['c']}** → a {c['c']} by {c['c']} square. How many tiles to add?"
        ),
    ),
    "sq_grow_to": (
        [{"n": 2, "m": 4, "N": 16}, {"n": 1, "m": 3, "N": 9}, {"n": 3, "m": 5, "N": 25}],
        lambda p: _grow_to(p["n"], p["m"]),
        "Pattern: find the new side with √, then **big square − small square**",
        lambda c: (
            f"Your turn: a **{c['n']} by {c['n']}** square grows to side √{c['N']}. How many tiles to add?"
        ),
    ),
    "sq_nearest": (
        [{"N": 7, "lo": 2, "hi": 3}, {"N": 14, "lo": 3, "hi": 4}, {"N": 20, "lo": 4, "hi": 5}],
        lambda p: _nearest(p["N"], p["lo"]),
        "Pattern: find the **next perfect square up**, then subtract",
        lambda c: (
            f"Your turn: **{c['N']}** tiles. Which perfect square comes next? How many to add?"
        ),
    ),
    "int_multi": (
        [{"a": -2, "b": 5, "c": 4}, {"a": -1, "b": 3, "c": 5}, {"a": -3, "b": 4, "c": 2}],
        lambda p: _multi(p["a"], p["b"], p["c"]),
        "Pattern: **one move at a time**: up first, then down",
        lambda c: (
            f"Your turn: start at **{c['a']}**, up {c['b']}, then down {c['c']}. Where after the first move? Then the second?"
        ),
    ),
    "co_rect": (
        [
            {"x1": 1, "y1": 1, "x2": 4, "y2": 3, "x": 1, "y": 3},
            {"x1": -1, "y1": 0, "x2": 2, "y2": 2, "x": -1, "y": 2},
            {"x1": 2, "y1": -1, "x2": -2, "y2": 1, "x": 2, "y": 1},
        ],
        lambda p: _rect_corner(p["x1"], p["y1"], p["x2"], p["y2"]),
        "Pattern: the missing corner takes **x from the corner above/below** and **y from the corner beside it**",
        lambda c: (
            f"Your turn: corners ({c['x1']}, {c['y1']}), ({c['x2']}, {c['y1']}), ({c['x2']}, {c['y2']}). Which x? Which y?"
        ),
    ),
    "int_add": (
        [{"a": -2, "b": 3}, {"a": -3, "b": 5}, {"a": -1, "b": 4}],
        lambda p: _int_add(p["a"], p["b"]),
        "Pattern: from below zero, **first climb to 0, then add what is left**",
        lambda c: (
            f"Your turn: start at **{c['a']}** and go up **{c['b']}**. How many steps to 0? How many are left?"
        ),
    ),
    "int_sub": (
        [{"a": 2, "b": 3}, {"a": 3, "b": 5}, {"a": 1, "b": 4}],
        lambda p: _int_sub(p["a"], p["b"]),
        "Pattern: **go down to 0 first, then keep going below 0**",
        lambda c: (
            f"Your turn: start at **{c['a']}** and go down **{c['b']}**. How far below 0 do you end?"
        ),
    ),
    "int_diff": (
        [{"a": -1, "b": 2}, {"a": -2, "b": 3}, {"a": -3, "b": 1}],
        lambda p: _int_diff(p["a"], p["b"]),
        "Pattern: **gap = steps below 0 + steps above 0**",
        lambda c: (
            f"Your turn: from **{c['a']}** to **{c['b']}**. Steps below 0? Steps above 0? Add them."
        ),
    ),
    "int_mul": (
        [{"a": -1, "b": 2}, {"a": -2, "b": 3}, {"a": -3, "b": 2}],
        lambda p: _int_mul(p["a"], p["b"]),
        "Pattern: **negative × positive = negative**. Add the same drop again and again",
        lambda c: (
            f"Your turn: **({c['a']}) × {c['b']}** is {c['b']} drops of {abs(c['a'])}. What is the total?"
        ),
    ),
    "co_read": (
        [{"x": 1, "y": 2}, {"x": 2, "y": -1}, {"x": -1, "y": 3}],
        lambda p: _co_read(p["x"], p["y"]),
        "Pattern: **(x, y)** = (how far across, how far up or down)",
        lambda c: "Your turn: how far across is your point? Then how far up or down?",
    ),
    "co_plot": (
        [{"x": 1, "y": 2}, {"x": 2, "y": -1}, {"x": -1, "y": 3}],
        lambda p: _co_read(p["x"], p["y"]),
        "Pattern: go **across by x first**, then **up or down by y**",
        lambda c: (
            f"Your turn: plot **({c['x']}, {c['y']})**. Across {c['x']} first, then {'up' if c['y'] > 0 else 'down'} {abs(c['y'])}."
        ),
    ),
    "co_mid": (
        [
            {"x1": 0, "y1": 0, "x2": 2, "y2": 0, "x": 1, "y": 0},
            {"x1": 0, "y1": 0, "x2": 4, "y2": 2, "x": 2, "y": 1},
            {"x1": -2, "y1": 0, "x2": 2, "y2": 4, "x": 0, "y": 2},
        ],
        lambda p: _co_mid(p["x1"], p["y1"], p["x2"], p["y2"]),
        "Pattern: midpoint = (**average of the x's**, **average of the y's**)",
        lambda c: (
            f"Your turn: halfway between ({c['x1']}, {c['y1']}) and ({c['x2']}, {c['y2']}). Add the x's and halve, then the y's."
        ),
    ),
}


def simplify(
    cid: str, current: dict[str, Any], unit: str = "tiles", slow: bool = False
) -> dict[str, Any] | None:
    """The simplified lesson for any topic: squares grow from 2 by 2; the others use two tiny examples."""
    if cid in ("sq_area", "sq_root", "sq_grow"):
        return build_up(cid, current, 4, unit, slow=slow)
    if cid not in TINY:
        return _generic_tiny(cid, current)
    pool, steps, pattern, yours = TINY[cid]
    own = SPECS[cid].answer(current)
    picks = [p for p in pool if SPECS[cid].answer(p) != own][:2]
    lines: list[str] = []
    frames: list[dict[str, Any]] = []
    for p in picks:
        for ln in steps(p):
            lines.append(ln)
            frames.append(dict(p))
    lines.append(pattern)
    frames.append(dict(picks[-1]))
    lines.append(yours(current))
    frames.append({**current, "_own": True})
    return {"lines": lines, "frames": frames, "params": frames[0]}


def _generic_tiny(cid: str, current: dict[str, Any]) -> dict[str, Any] | None:
    """v60: the simplified lesson for ANY kind without a hand-made TINY entry: two small examples worked with the
    kind's own teacher-written steps (numbers from the engine), the idea in one line, then the child's own problem.
    So a new kind gets 'I don't get it' help on day one."""
    if cid not in SPECS:
        return None
    c = content.concept(cid)
    steps = c.get("steps") or []
    if not steps:
        return None
    rng = random.Random(hash(cid) & 0xFFFF)
    own = SPECS[cid].answer(current)
    picks: list[dict[str, Any]] = []
    for _ in range(40):
        p = SPECS[cid].pick(
            1 if _ < 20 else 2, rng
        )  # gentle numbers first; wider if gentle ones all match
        if SPECS[cid].answer(p) != own and all(
            SPECS[cid].answer(p) != SPECS[cid].answer(q) for q in picks
        ):
            picks.append(p)
        if len(picks) == 2:
            break
    if len(picks) < 2:
        return None
    lines: list[str] = []
    frames: list[dict[str, Any]] = []
    for p in picks:
        f = all_facts(cid, p)
        for i, st in enumerate(steps):
            lines.append(("Tiny one: " if i == 0 else "") + fill(st, f))
            frames.append(dict(p))
    lines.append("Pattern: " + (c.get("explain", {}).get("simple") or c.get("plan", [""])[0]))
    frames.append(dict(picks[-1]))
    lines.append(your_turn(cid, current))
    frames.append({**current, "_own": True})
    return {"lines": lines, "frames": frames, "params": frames[0]}


def your_turn(cid: str, current: dict[str, Any], unit: str = "tiles") -> str:
    """The last board line of any lesson: the child's own problem as a question (never its answer)."""
    if cid in TINY:
        return TINY[cid][3](current)
    if cid not in (
        "sq_area",
        "sq_root",
        "sq_grow",
        "int_add",
        "int_sub",
        "int_mul",
        "int_diff",
        "co_read",
        "co_plot",
        "co_mid",
    ):
        # v60: any other kind asks its own practice question
        if cid in practice.Q:
            return "Your turn: " + fill_q(cid, current)
    n: Any = current.get("n")
    if cid == "sq_area":
        return f"Your turn: **{n} rows** of **{n}** {unit}. How many in all?"
    if cid == "sq_root":
        return f"Your turn: **{current.get('N')}** {unit} in a square. How many along one side?"
    if cid == "sq_grow":
        return f"Your turn: **{n} by {n} → {n + 1} by {n + 1}**. How many new {unit}?"
    return "Your turn: try your own problem now!"


def rectangle(
    cid: str, current: dict[str, Any], rows: int, cols: int, unit: str = "tiles"
) -> dict[str, Any] | None:
    """'Show me a 3 x 8 rectangle' in a squares lesson: draw it, add it up row by row, and contrast it with a square.
    The squares shown at the end skip the child's own square, so its answer is never given away."""
    if not cid.startswith("sq_") or not (1 <= rows <= 12 and 1 <= cols <= 12):
        return None
    rect = {"rows": rows, "cols": cols}
    lines = [
        f"A **{rows} by {cols}** rectangle: {rows} rows, **{cols}** {unit} in each row",
        f"Add the rows: {' + '.join([str(cols)] * rows)} = **{rows * cols}**. So {rows} × {cols} = {rows * cols}",
    ]
    frames = [dict(rect), dict(rect)]
    if rows == cols:
        lines.append(
            f"Rows and columns are the same ({rows}), so this one IS a square: {rows}² = {rows * rows}"
        )
        frames.append(dict(rect))
    else:
        lines.append(
            f"Rows ({rows}) and columns ({cols}) are different, so it's a **rectangle**, not a square"
        )
        frames.append(dict(rect))
        own = current.get("n")
        squares = [k for k in (rows, cols) if k != own and k <= 12]
        if squares:
            k = squares[0]
            lines.append(
                f"A square needs the same number both ways: **{k} by {k}** = {k} × {k} = **{k * k}**"
            )
            frames.append({"n": k, "N": k * k, "n1": k + 1})
    lines.append(your_turn(cid, current, unit))
    frames.append({**current, "_own": True})
    return {
        "lines": lines,
        "frames": frames,
        "params": frames[0],
        "label": f"a {rows} by {cols} rectangle",
    }


def fill_q(cid: str, current: dict[str, Any]) -> str:
    return fill(practice.Q[cid], practice._facts(cid, current))
