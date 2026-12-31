"""v54 questions that look normal but CAN'T be answered (the habit: check a question makes sense before solving it).

Each builder makes one such question from random numbers, with what most people answer (the trap) and why the question
itself is broken. They appear now and then, never in gentle mode, and never count against the child: spotting it earns a
'question detective' bonus; answering anyway just shows why it can't be done.

Ported from Quest Companion v68.3 (backend/app/flaws.py).
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from typing import Any


# v64: "pic" = what "draw it" shows for the Class 8 questions: the facts as a picture, never the verdict
def _neg_area(rng: random.Random) -> dict[str, Any]:
    n = rng.randint(4, 12)
    return {
        "id": "neg_area",
        "story": f"A square rangoli on the school floor has an area of **−{n * n}** square units.",
        "question": "How long is each side?",
        "trap": n,
        "why": [
            "An area counts squares of floor, so it can **never be negative**: you can't have fewer than zero tiles.",
            f"Even a negative side squares to a positive number: (−{n}) × (−{n}) is positive.",
            f"So no square has an area of −{n * n}. The question can't be answered.",
        ],
        "hint": "Read the numbers slowly. Could a real floor have that area?",
        "pic": {"kind": "neg_area", "area": -(n * n)},
    }


def _clash(rng: random.Random) -> dict[str, Any]:
    n = rng.randint(4, 11)
    k = rng.choice([3, 5, 6, 7, 10])
    return {
        "id": "clash",
        "story": f"A square photo frame has a perimeter of **{4 * n} cm** and an area of **{n * n + k} cm²**.",
        "question": "How long is one side of the frame?",
        "trap": n,
        "why": [
            f"The perimeter says each side is {4 * n} ÷ 4 = **{n} cm**.",
            f"But then the area must be {n} × {n} = **{n * n} cm²**, not {n * n + k} cm².",
            "The two facts **disagree**, so no square fits both. The question can't be answered.",
        ],
        "hint": "Each fact gives you the side. Do both facts give the same side?",
        "pic": {"kind": "clash", "perimeter": 4 * n, "area": n * n + k},
    }


def _not_square(rng: random.Random) -> dict[str, Any]:
    r = rng.randint(5, 12)
    N = rng.randint(r * r + 2, (r + 1) ** 2 - 2)
    return {
        "id": "not_square",
        "story": f"A square courtyard is tiled with exactly **{N}** whole square tiles, none cut.",
        "question": "How many tiles are along one side?",
        "trap": r,
        "why": [
            f"{r} × {r} = {r * r} and {r + 1} × {r + 1} = {(r + 1) ** 2}.",
            f"{N} sits **between** them, so no whole number of tiles makes a square of {N}.",
            "A square of whole tiles must be a perfect square. The question can't be answered.",
        ],
        "hint": "Is that number of tiles a perfect square?",
        "pic": {"kind": "not_square", "tiles": N},
    }


def _ends_bad(rng: random.Random) -> dict[str, Any]:
    while True:
        N = rng.randint(120, 990)
        if N % 10 in (2, 3, 7, 8):
            break
    return {
        "id": "ends_bad",
        "story": f"Riya says **{N}** is a perfect square.",
        "question": f"What whole number, times itself, makes {N}?",
        "trap": math.isqrt(N),
        "why": [
            "Look at the last digits of squares: 0², 1², 2² … 9² end in 0, 1, 4, 9, 6, 5, 6, 9, 4, 1.",
            f"No square ends in 2, 3, 7 or 8, and {N} ends in **{N % 10}**.",
            f"So {N} is not a perfect square, and Riya is wrong. The question can't be answered with a whole number.",
        ],
        "hint": "Check the last digit. Which digits can a square end in?",
        "pic": {"kind": "ends_bad", "n": N},
    }


def _lift(rng: random.Random) -> dict[str, Any]:
    a = rng.randint(2, 5)
    b = a + rng.randint(2, 4)
    return {
        "id": "lift",
        "story": f"A building has floors **0 (ground) to 10**, and **no basement**. A lift is on floor {a} and goes **down {b} floors**.",
        "question": "Which floor does it stop at?",
        "trap": a - b,
        "why": [
            f"{a} − {b} is below zero, but this building has **no floors below 0**.",
            f"The lift can only go down {a} floors before it reaches the ground.",
            "So the trip in the question is impossible. The question can't be answered.",
        ],
        "hint": "Work it out, then check: does that floor exist in this building?",
    }


def _fell_up(rng: random.Random) -> dict[str, Any]:
    a = -rng.randint(2, 9)
    b = rng.randint(2, 12)
    return {
        "id": "fell_up",
        "story": f"In Leh, the temperature **fell** from **{a}°C** at night to **{b}°C** at noon.",
        "question": "By how many degrees did it fall?",
        "trap": b - a,
        "why": [
            f"Going from {a}°C to {b}°C is going **up**: {b} is higher than {a}.",
            "So the temperature **rose**. It didn't fall at all.",
            "The story contradicts itself. The question can't be answered as asked.",
        ],
        "hint": "Which is warmer, the start or the end?",
    }


def _two_neg(rng: random.Random) -> dict[str, Any]:
    a = rng.randint(2, 9)
    b = rng.randint(2, 9)
    return {
        "id": "two_neg",
        "story": f"A negative number times another negative number gives **−{a * b}**. One of them is **−{a}**.",
        "question": "What is the other number?",
        "trap": b,
        "why": [
            "Negative × negative is always **positive**.",
            f"So two negative numbers can never multiply to −{a * b}.",
            "No such number exists. The question can't be answered.",
        ],
        "hint": "What sign do you get when you multiply two negatives?",
    }


def _neg_share(rng: random.Random) -> dict[str, Any]:
    k = rng.randint(3, 8)
    q = rng.randint(3, 9)
    return {
        "id": "neg_share",
        "story": f"**{k * q}** sweets are shared equally among **−{k}** children.",
        "question": "How many sweets does each child get?",
        "trap": -q,
        "why": [
            f"You can have {k} children, or none, but never **−{k}** children.",
            "A negative number of children makes no sense in real life.",
            "So the sharing can't happen. The question can't be answered.",
        ],
        "hint": "Read the story again. Does every number make sense for real things?",
    }


def _on_axis(rng: random.Random) -> dict[str, Any]:
    v = rng.choice([-5, -4, -3, -2, 2, 3, 4, 5])
    pt, axis = ((0, v), "y") if rng.random() < 0.5 else ((v, 0), "x")
    return {
        "id": "on_axis",
        "story": f"A treasure is marked at the point **({pt[0]}, {pt[1]})** on the map grid.",
        "question": "In which quadrant (1, 2, 3 or 4) is the treasure?",
        "trap": 1 if v > 0 else (2 if axis == "y" else 3),
        "why": [
            f"One coordinate is **0**, so the point is **on the {axis}-axis**.",
            "Points on an axis sit on the border between quadrants: they are in **no** quadrant.",
            "So the question can't be answered with 1, 2, 3 or 4.",
        ],
        "hint": "Look at both numbers. Is the point inside a quarter, or on a line?",
    }


BUILDERS: dict[str, Callable[[random.Random], dict[str, Any]]] = {
    "neg_area": _neg_area,
    "clash": _clash,
    "not_square": _not_square,
    "ends_bad": _ends_bad,
    "lift": _lift,
    "fell_up": _fell_up,
    "two_neg": _two_neg,
    "neg_share": _neg_share,
    "on_axis": _on_axis,
}
FOR_TOPIC = {
    "sq_area": ["neg_area", "clash", "ends_bad"],
    "sq_root": ["not_square", "ends_bad", "neg_area"],
    "sq_grow": ["clash", "neg_area"],
    "int_add": ["lift", "fell_up"],
    "int_sub": ["lift", "fell_up"],
    "int_diff": ["fell_up", "lift"],
    "int_mul": ["two_neg", "neg_share"],
    "co_read": ["on_axis"],
    "co_plot": ["on_axis"],
    "co_mid": ["on_axis"],
}


def make(topic: str, rng: random.Random, used: list[str]) -> dict[str, Any] | None:
    ids = FOR_TOPIC.get(topic)
    if not ids:
        return None
    fresh = [i for i in ids if i not in used] or ids
    return {**BUILDERS[rng.choice(fresh)](rng), "tries": 0, "hints": 0}
