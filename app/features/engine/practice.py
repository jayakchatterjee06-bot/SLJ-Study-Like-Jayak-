"""Practice: quick quizzes and exercise sets. Every question is made from the same maths engine as the
lessons (numbers picked inside the teacher's ranges, answers computed in Python), so the marking is always
right. Wrong options are the real mistakes students make, and choosing one gets the matching tip.

Question types:
  check   the concept's researched check-your-understanding question (content/.../explain.check)
  mcq     numbers question with 3 options: the answer + typical wrong answers
  number  type the answer

Ported from Quest Companion v68.3 (backend/app/practice.py).
"""

from __future__ import annotations

import random
import re
import uuid
from typing import Any

from app.features.engine import content
from app.features.engine.concepts import SPECS, all_facts, show
from app.features.engine.generator import fill

LEVEL = {"easy": 1, "medium": 2, "spicy": 3}
Q = {
    "int_add": "Work out ${a} + {b}$.",
    "int_sub": "Work out ${a} - {b}$.",
    "int_diff": "How far apart are ${a}$ and ${b}$ on the number line?",
    "int_mul": "Work out $({a}) \\times {b}$.",
    "sq_area": "Work out ${n}^2$.",
    "sq_root": "Work out $\\sqrt{{{N}}}$.",
    "sq_grow": "A ${n} \\times {n}$ square of tiles grows to ${n1} \\times {n1}$. How many tiles are added?",
    "co_read": "A point is {x_abs} squares {x_dir} of the origin and {y_abs} squares {y_dir}. What are its coordinates?",
    "co_plot": "To plot $({x}, {y})$, what do you do from the origin?",
    "co_mid": "What is the midpoint of $({x1}, {y1})$ and $({x2}, {y2})$?",
    "sq_units": "What is the last digit of ${n}^2$?",
    "sq_oddsum": "Work out $1 + 3 + 5 + \\dots + {last}$.",
    "sq_perfect": "Which of {a}, {b}, {c} is a perfect square?",
    "sq_count": "How many square numbers are there from {a} to {b}?",
    "sq_multiplier": "What is the smallest number to multiply {N} by to get a perfect square?",
    "int_missing": "${a} + ? = {c}$. What is the missing number?",
    "int_order": "Which is the smallest: {n1}, {n2}, {n3}, {n4}?",
    "int_div": "Work out ${N} \\div {b}$.",
    "int_pattern": "What comes next: {t1}, {t2}, {t3}, {t4}, …?",
    "co_quadrant": "Which quadrant is $({x}, {y})$ in?",
    "co_dist": "How far apart are $({x1}, {y1})$ and $({x2}, {y2})$?",
    "co_reflect": "Reflect $({px}, {py})$ in the {axis}-axis. Where is the image?",
    "co_translate": "Move $({x0}, {y0})$ {dx} {xdir} and {dy} {ydir}. Where is it now?",
    "sq_rect2sq": "A rectangle has {r} rows of {c} tiles. How many tiles turn it into a ${c} \\times {c}$ square?",
    "sq_grow_to": "A ${n} \\times {n}$ square grows into a square with side $\\sqrt{{{N}}}$. How many tiles are added?",
    "sq_nearest": "You have {N} tiles. What is the fewest you must add to make a perfect square?",
    "int_multi": "Start at ${a}$, go up {b}, then down {c}. Where do you end?",
    "co_rect": "A rectangle has corners $({x1}, {y1})$, $({x2}, {y1})$ and $({x2}, {y2})$. Where is the fourth corner?",
    # v60
    "sq_end5": "Work out ${n}^2$ (it ends in 5: use the shortcut).",
    "sq_zeros": "Work out ${n}^2$.",
    "sq_identity": "Work out ${n}^2$ by splitting it into ${T} + {b}$.",
    "sq_estimate": "√{N} lies between two whole numbers. What is the smaller one?",
    "int_bodmas": "Work out ${c} + (-{a}) \\times {b}$.",
    # v61
    "int_tokens": "{r} red tokens ($-1$ each) and {g} green tokens ($+1$ each). What number do they make?",
    "int_subneg": "Work out ${a} - (-{b})$.",
    "int_negneg": "Work out $(-{a}) \\times (-{b})$.",
    "sq_gap": "How many whole numbers lie between ${n2}$ and ${n12}$?",
    "sq_border": "A {n} by {n} square gets a path one tile wide all round. How many path tiles?",
    "co_axis": "A point is {d} units {dir} of the origin, on the {axis}-axis. What are its coordinates?",
    "co_axisdist": "How far is $({x}, {y})$ from the {axis}-axis?",
    "co_end": "$M({mx}, {my})$ is the midpoint of $AB$ and $A$ is $({x1}, {y1})$. Where is $B$?",
    "co_diag": "What is the straight-line distance from $({x1}, {y1})$ to $({x2}, {y2})$?",
    "co_area": "A rectangle has opposite corners $({x1}, {y1})$ and $({x2}, {y2})$. What is its area in squares?",
}


def _facts(cid: str, p: dict[str, Any]) -> dict[str, Any]:
    f = dict(all_facts(cid, p))
    if cid in ("co_read", "co_plot"):
        f.update(
            x_abs=abs(p["x"]),
            y_abs=abs(p["y"]),
            x_dir="right" if p["x"] > 0 else "left",
            y_dir="up" if p["y"] > 0 else "down",
        )
    return f


def _why(cid: str, f: dict[str, Any]) -> str:
    steps = [
        x
        for x in (re.sub(r"\*\*", "", fill(s, f)) for s in content.concept(cid)["steps"])
        if x.strip()
    ]
    return " → ".join(steps)


def _move(x: int, y: int) -> str:
    return f"go {abs(x)} {'right' if x > 0 else 'left'}, then {abs(y)} {'up' if y > 0 else 'down'}"


def question(cid: str, level: str, rng: random.Random, kind: str | None = None) -> dict[str, Any]:
    """One practice/quiz question of this kind and level (numbers from the engine), with its why and tips."""
    spec, c = SPECS[cid], content.concept(cid)
    if kind == "check" and c.get("explain", {}).get("check"):
        ch = c["explain"]["check"]
        return {
            "cid": cid,
            "type": "mcq",
            "prompt": ch["q"],
            "options": list(ch["options"]),
            "answer": ch["correct"],
            "why": ch["why"],
            "tips": {},
            "tag": "idea check",
        }
    p = spec.pick(LEVEL.get(level, 2), rng)
    f = _facts(cid, p)
    ans = spec.answer(p)
    prompt = fill(Q[cid], f)
    wrongs = {k: v for k, v in spec.wrong(p).items() if v != ans and v != -999}
    tips = {k: fill(c["misconceptions"].get(k, ""), f) for k in wrongs}
    if cid == "co_plot":
        opts = [(_move(*ans), None)] + [(_move(*v), k) for k, v in wrongs.items()]
    elif spec.kind == "number" and (kind == "number" or (kind is None and rng.random() < 0.45)):
        return {
            "cid": cid,
            "type": "number",
            "prompt": prompt,
            "answer": ans,
            "why": _why(cid, f),
            "tips": {str(v): tips[k] for k, v in wrongs.items()},
            "tag": c["title"],
        }
    else:
        opts = [(show(ans), None)] + [(show(v), k) for k, v in wrongs.items()]
        if len(opts) < 3 and isinstance(ans, int):
            opts.append((show(ans + rng.choice([-2, -1, 1, 2])), None))
    seen: set[str] = set()
    uniq: list[tuple[str, str | None]] = []
    for text, k in opts:
        if text not in seen:
            seen.add(text)
            uniq.append((text, k))
    uniq = uniq[:3]
    correct_text = uniq[0][0]
    rng.shuffle(uniq)
    return {
        "cid": cid,
        "type": "mcq",
        "prompt": prompt,
        "options": [t for t, _ in uniq],
        "answer": [t for t, _ in uniq].index(correct_text),
        "why": _why(cid, f),
        "tips": {str(i): tips[k] for i, (_, k) in enumerate(uniq) if k and tips.get(k)},
        "tag": c["title"],
    }


def make(
    cids: list[str],
    n: int,
    level: str,
    rng: random.Random,
    with_check: bool = True,
    kind: str | None = None,
) -> list[dict[str, Any]]:
    """kind: 'number' (type the answer), 'mcq' (options) or None (a mix). Different kinds of question rotate through cids."""
    qs: list[dict[str, Any]] = []
    if with_check and kind != "number":
        qs.append(question(cids[0], level, rng, "check"))
    i = tries = 0
    while len(qs) < n and tries < n * 6:
        tries += 1
        q = question(cids[i % len(cids)], level, rng, kind if kind in ("number", "mcq") else None)
        i += 1
        if all(q["prompt"] != o["prompt"] for o in qs):
            qs.append(q)
    return qs


def public(q: dict[str, Any]) -> dict[str, Any]:
    return {k: q[k] for k in ("type", "prompt", "options", "tag", "cid") if k in q}


def mark(q: dict[str, Any], given: str) -> dict[str, Any]:
    if q["type"] == "mcq":
        try:
            pick = int(given)
        except (TypeError, ValueError):
            return {"ok": False, "error": "pick an option"}
        right = pick == q["answer"]
        tip = "" if right else q["tips"].get(str(pick), "")
        return {
            "ok": True,
            "correct": right,
            "answer": q["options"][q["answer"]],
            "why": q["why"],
            "tip": tip,
        }
    value = content.parse_answer(given or "", "number")
    if value is None:
        return {"ok": False, "error": "type a number"}
    right = value == q["answer"]
    return {
        "ok": True,
        "correct": right,
        "answer": show(q["answer"]),
        "why": q["why"],
        "tip": "" if right else q["tips"].get(str(value), ""),
    }


class Quizzes:
    """Per-session store; answers never leave the server until marked."""

    def __init__(self) -> None:
        self.items: dict[str, list[dict[str, Any]]] = {}

    def new(self, qs: list[dict[str, Any]]) -> str:
        qid = uuid.uuid4().hex[:10]
        self.items[qid] = qs
        if len(self.items) > 30:
            self.items.pop(next(iter(self.items)))
        return qid
