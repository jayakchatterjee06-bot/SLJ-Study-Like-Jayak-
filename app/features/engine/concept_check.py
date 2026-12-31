"""The concept check: a short test of UNDERSTANDING (not drill), 5 questions of different kinds, every one made and
marked by the engine:

  • tricky     – a claim that surprises children: Always / Sometimes / Never true, or True / False (predict, then see why)
  • mistake    – a worked solution with one planted mistake (one of the topic's known mix-ups): tap the wrong line,
                 then say what went wrong. Sometimes nothing is wrong, and saying so is the right answer.
  • picture    – match a picture to the sum, square or point it shows (another way of seeing the same idea)
  • reverse    – the idea run backwards: find the missing number
  • compare    – which is bigger? (numbers the engine works out)
  • invent     – make up your own example ("an addition with a negative number whose answer is 4"), checked by the engine

The answers never leave the server until the child has answered, and no question uses the child's own problem.

Ported from Quest Companion v68.3 (backend/app/concept_check.py).
"""

from __future__ import annotations

import math
import random
import re
import uuid
from typing import Any

from app.features.engine import bank, content
from app.features.engine.audit import safe_eval
from app.features.engine.concepts import DIAGNOSE, SPECS, all_facts, show
from app.features.engine.generator import fill

TITLES = {
    "int_add": "adding to a negative number",
    "int_sub": "taking away",
    "int_mul": "multiplying integers",
    "int_diff": "gaps on the number line",
    "int_order": "ordering integers",
    "int_div": "dividing integers",
    "int_missing": "missing numbers",
    "int_pattern": "integer patterns",
    "sq_area": "squaring a number",
    "sq_root": "square roots",
    "sq_grow": "growing squares",
    "sq_units": "last digits of squares",
    "sq_oddsum": "odd numbers and squares",
    "sq_perfect": "perfect squares",
    "sq_count": "counting squares",
    "sq_multiplier": "making a perfect square",
    "co_read": "reading a point",
    "co_plot": "plotting a point",
    "co_mid": "midpoints",
    "co_quadrant": "quadrants",
    "co_dist": "distance along an axis",
    "co_reflect": "reflections",
    "co_translate": "moving a point",
    "sq_end5": "squares ending in 5",
    "sq_zeros": "squaring tens and hundreds",
    "sq_identity": "squaring by splitting",
    "sq_estimate": "estimating square roots",
    "int_bodmas": "order of operations",
    "co_area": "area on a grid",
    "int_tokens": "zero pairs",
    "int_subneg": "taking away a negative",
    "int_negneg": "negative times negative",
    "sq_gap": "numbers between squares",
    "sq_border": "a path round a square",
    "co_axis": "points on an axis",
    "co_axisdist": "distance to an axis",
    "co_end": "the other end",
    "co_diag": "the straight-line distance",
}
FAMILY = {
    7: [
        "int_add",
        "int_sub",
        "int_mul",
        "int_diff",
        "int_order",
        "int_div",
        "int_missing",
        "int_pattern",
        "int_tokens",
        "int_subneg",
        "int_negneg",
    ],
    8: [
        "sq_area",
        "sq_root",
        "sq_grow",
        "sq_units",
        "sq_oddsum",
        "sq_perfect",
        "sq_count",
        "sq_multiplier",
        "sq_gap",
        "sq_border",
    ],
    9: [
        "co_read",
        "co_plot",
        "co_mid",
        "co_quadrant",
        "co_dist",
        "co_reflect",
        "co_translate",
        "co_axis",
        "co_axisdist",
        "co_end",
        "co_diag",
    ],
}
FORMS = ["tricky", "mistake", "picture", "reverse", "invent"]
LABEL = {
    "tricky": "🤔 Tricky claim",
    "mistake": "🔍 Spot the mistake",
    "picture": "🖼 Match the picture",
    "reverse": "↩️ Run it backwards",
    "compare": "⚖️ Which is bigger?",
    "invent": "✏️ Make your own",
    "whatif": "💭 What if…?",
}


def minus(v: Any) -> str:
    return show(v).replace("-", "−")


def br(v: Any) -> str:
    """A number inside a sum: negatives in brackets, (−1)."""
    return f"({minus(v)})" if isinstance(v, (int, float)) and v < 0 else minus(v)


def _fresh(
    cid: str, rng: random.Random, avoid: dict[str, Any] | None, spice: int = 2
) -> dict[str, Any]:
    """New numbers for this kind of question, never the child's own problem (or its answer)."""
    own = SPECS[cid].answer(avoid) if avoid and cid in SPECS else None
    parts = {abs(x) for x in (own if isinstance(own, tuple) else (own,)) if isinstance(x, int)}

    def shows_own(
        p: dict[str, Any],
    ) -> bool:  # none of the example's numbers is the child's answer either
        vals = [v for v in p.values() if isinstance(v, int) and not isinstance(v, bool)]
        ans = SPECS[cid].answer(p)
        vals += [x for x in (ans if isinstance(ans, tuple) else (ans,)) if isinstance(x, int)]
        return any(abs(v) in parts for v in vals if abs(v) >= 2)

    first: dict[str, Any] | None = None
    for _ in range(80):
        p = SPECS[cid].pick(spice, rng)
        if p != avoid and SPECS[cid].answer(p) != own:
            first = first or p
            if not shows_own(p):
                return p
    return first or SPECS[cid].pick(spice, rng)


# ---------------------------------------------------------------- what if…? (after an explanation)
def whatif(cid: str, rng: random.Random, avoid: dict[str, Any] | None) -> dict[str, Any] | None:
    """The same kind of question with one thing changed: can they carry the idea over? The wrong options are the real
    mix-ups for this kind (so a wrong pick says which one). Never the child's own problem or its answer."""
    if cid not in SPECS:
        return None
    spec = SPECS[cid]
    for _ in range(12):
        p = _fresh(cid, rng, avoid)
        ans = spec.answer(p)
        right = minus(ans) if not isinstance(ans, tuple) else show(ans).replace("-", "−")
        wrongs = {
            k: v
            for k, v in spec.wrong(p).items()
            if v != ans and v != -999 and not (isinstance(v, tuple) and -999 in v)
        }
        wl = [
            (minus(v) if not isinstance(v, tuple) else show(v).replace("-", "−"))
            for v in wrongs.values()
        ]
        tags = {w: DIAGNOSE.get(cid, {}).get(k, "") for w, k in zip(wl, wrongs, strict=False)}
        if isinstance(ans, int):
            wl += [minus(ans + d) for d in (1, -1, 2, 10)]
        q = _question(cid, p)
        simple = (content.concept(cid).get("explain", {}) or {}).get("simple", "")
        item = _mcq(
            "whatif",
            cid,
            f"What if the numbers change? **{q}**",
            "Use the same idea. Which is right?",
            right,
            wl,
            rng,
            None,
            f"{simple} So the answer is **{right}**.".strip(),
            {k: v for k, v in tags.items() if v},
        )
        if item:
            return item
    return None


# ---------------------------------------------------------------- tricky claims
def tricky(
    grade: int, rng: random.Random, prefer: list[str], used: set[str]
) -> dict[str, Any] | None:
    pool = [x for x in bank.BANK if x["g"] == grade and x["claim"] not in used]
    if not pool:
        return None
    liked = [x for x in pool if x["idea"] in prefer]
    it = rng.choice(liked or pool)
    used.add(it["claim"])
    opts = bank.ASN if it["kind"] == "asn" else bank.TF
    return {
        "form": "tricky",
        "idea": it["idea"],
        "prompt": f"**{it['claim']}**",
        "ask": "Is it always true, sometimes true, or never true?"
        if it["kind"] == "asn"
        else "True or false?",
        "options": opts,
        "_answer": it["answer"],
        "_why": it["why"],
        "_picture": it.get("pic"),
        "_tags": {},
        "_authored": bool(it.get("authored")),
    }


# ---------------------------------------------------------------- spot the mistake
def _bold_swap(line: str, good: str, bad: str) -> str:
    """Only a result the working states (in bold) is changed: never a number that merely looks the same."""
    return line.replace(f"**{good}**", f"**{bad}**")


def mistake(
    cid: str, rng: random.Random, avoid: dict[str, Any] | None, want: str | None = None
) -> dict[str, Any] | None:
    """A correct worked solution with ONE known mix-up planted where it first shows, carried through to the end
    (as a child's working would be). About 1 in 5 has no mistake at all."""
    if cid not in SPECS or cid not in DIAGNOSE:
        return None
    for _ in range(12):
        p = _fresh(cid, rng, avoid)
        facts = all_facts(cid, p)
        steps = [fill(s, facts) for s in content.concept(cid)["steps"] if s.strip()]
        ans = SPECS[cid].answer(p)
        wrongs = {
            k: v
            for k, v in SPECS[cid].wrong(p).items()
            if k in DIAGNOSE[cid]
            and v != ans
            and v != -999
            and not (isinstance(v, tuple) and -999 in v)
        }  # (-999: 'this mix-up can't happen here')
        if len(steps) < 2 or not wrongs:
            continue
        reasons_all = list(dict.fromkeys(DIAGNOSE[cid].values()))
        if want in wrongs:  # the mix-up the child just made and fixed: plant exactly that one
            wrongs = {want: wrongs[want]}
        elif rng.random() < 0.2:  # nothing wrong: trusting correct work is part of understanding
            return {
                "form": "mistake",
                "idea": cid,
                "prompt": f"Riya solved this. **{_question(cid, p)}**",
                "ask": "Tap the line with the mistake, or tap **No mistake**.",
                "steps": steps,
                "options": ["No mistake"],
                "_line": "none",
                "_reason": None,
                "_reasons": [],
                "_why": "Every line is right! Checking work and trusting it when it's right is a skill too.",
                "_tags": {},
                "_fix": minus(ans),
            }
        tag, bad = rng.choice(list(wrongs.items()))
        parts = list(zip(ans, bad, strict=False)) if isinstance(ans, tuple) else [(ans, bad)]
        if isinstance(ans, tuple) and ans[0] == ans[1]:
            continue  # (3, 3): can't tell which line a planted 3 belongs to
        first: int | None = None
        shown = list(steps)
        for i, line in enumerate(steps):
            new = line
            swaps = [(str(g), str(w)) for g, w in parts if g != w]
            for k, (good, _) in enumerate(
                swaps
            ):  # all at once (a swapped point must not swap back)
                new = _bold_swap(new, good, f"\x00{k}\x00")
            pos = new.find("\x00")
            if pos >= 0 and not isinstance(
                ans, tuple
            ):  # the wrong value carries on AFTER the slip, in that line ('so 10 squared is 36')
                cut = new.find("\x00", pos + 1) + 1
                new = new[:cut] + re.sub(
                    rf"(?<![\d.−-]){re.escape(str(ans))}(?![\d.])", str(bad), new[cut:]
                )
            for k, (_, wrong) in enumerate(swaps):
                new = new.replace(f"\x00{k}\x00", wrong)
            if isinstance(ans, tuple):
                new = new.replace(show(ans), show(bad))
            if new != line:
                shown[i] = new
                first = i if first is None else first
        if first is None:
            continue
        reason = DIAGNOSE[cid][tag]
        others = [r for r in reasons_all if r != reason]
        generic = ["a slip in the adding", "copying the question wrongly", "the order of the steps"]
        opts = [reason] + rng.sample(others, min(2, len(others)))
        opts += [g for g in generic if g not in opts][: max(0, 3 - len(opts))]
        rng.shuffle(opts)
        return {
            "form": "mistake",
            "idea": cid,
            "prompt": f"Riya solved this. **{_question(cid, p)}**",
            "ask": "Tap the line with the mistake, or tap **No mistake**.",
            "steps": shown,
            "options": ["No mistake"],
            "_line": first,
            "_reason": reason,
            "_reasons": opts,
            "_tag": tag,
            "_correct_line": steps[first],
            "_why": f"Line {first + 1} should say: {steps[first]}",
            "_tags": {tag: reason},
            "_fix": minus(ans),
        }
    return None


def _question(cid: str, p: dict[str, Any]) -> str:
    """A one-line question for the worked solution (from the topic's own example question, with these numbers)."""
    q = {
        "int_add": "What is {a} + {b}?",
        "int_sub": "What is {a} − {b}?",
        "int_mul": "What is {a} × {b}?",
        "int_diff": "How far is it from {a} to {b}?",
        "sq_area": "What is {n}²?",
        "sq_root": "What is √{N}?",
        "sq_grow": "How many tiles grow a {n} by {n} square into a {n1} by {n1} square?",
        "co_mid": "What is the midpoint of ({x1}, {y1}) and ({x2}, {y2})?",
        "co_read": "Where is the point ({x}, {y})?",
        "co_plot": "Where does the point ({x}, {y}) go?",
        "int_order": "Which is the lowest of {n1}, {n2}, {n3}, {n4}?",
        "int_div": "What is {N} ÷ {b}?",
        "int_missing": "What goes in the box: {a} + ☐ = {c}?",
        "int_pattern": "What comes next: {t1}, {t2}, {t3}, …?",
        "sq_units": "What is the last digit of {n}²?",
        "sq_oddsum": "What do the odd numbers from 1 to {last} add up to?",
        "sq_perfect": "Which of {a}, {b}, {c} is a perfect square?",
        "sq_count": "How many square numbers are there from {a} to {b}?",
        "sq_multiplier": "What is the smallest number to multiply {N} by to make a perfect square?",
        "co_quadrant": "Which quadrant is ({x}, {y}) in?",
        "co_dist": "How far is ({x1}, {y1}) from ({x2}, {y2})?",
        "co_reflect": "Reflect ({px}, {py}) in the {axis}-axis. Where does it land?",
        "co_translate": "Move ({x0}, {y0}) {dx} {xdir} and {dy} {ydir}. Where does it land?",
    }.get(cid)
    if q:
        try:
            return q.format(**p).replace("-", "−")
        except (KeyError, IndexError):
            pass
    return "Is this working right?"


# ---------------------------------------------------------------- match the picture
def picture(cid: str, rng: random.Random, avoid: dict[str, Any] | None) -> dict[str, Any] | None:
    """A 'which picture/sum matches' question (choose the expression that shows the situation)."""
    if cid in ("int_add", "int_sub"):
        p = _fresh(cid, rng, avoid)
        a, b = p["a"], p["b"]
        sign = "+" if cid == "int_add" else "−"
        right = f"{minus(a)} {sign} {b}"
        wrong = [
            f"{minus(a)} {'−' if sign == '+' else '+'} {b}",
            f"{minus(-a)} {sign} {b}",
            f"{b} {sign} {minus(a)}" if cid == "int_sub" else f"{minus(a)} {sign} {minus(-b)}",
        ]
        total = abs((a + b if cid == "int_add" else a - b) - a)
        pic = {
            "type": "number_line",
            "mode": "play",
            "reveal": 3,
            "params": {"concept": cid, "a": a, "b": b, "at": total, "quiz": True},
        }
        tags = {wrong[0]: "which way the move goes", wrong[1]: "where it starts"}
        return _mcq(
            "picture",
            cid,
            "Which sum does this number line show?",
            None,
            right,
            wrong,
            rng,
            pic,
            f"It starts at **{minus(a)}** and moves **{b} {'up' if sign == '+' else 'down'}**: {right}.",
            tags,
        )
    if cid in ("sq_area", "sq_root"):
        n = _fresh("sq_area", rng, avoid)["n"]
        n = max(3, min(n, 9))
        pic = {
            "type": "square_tiles",
            "mode": "static",
            "reveal": 0,
            "params": {"concept": "sq_area", "rows": n, "cols": n, "n": n, "quiz": True},
        }
        right = f"{n}² = {n * n}"
        wrong = [f"{n} × 2 = {2 * n}", f"{n} + {n} + {n} + {n} = {4 * n}", f"{n}³ = {n**3}"]
        tags = {wrong[0]: "squaring vs. doubling", wrong[1]: "filling vs. going round the edge"}
        return _mcq(
            "picture",
            "sq_area",
            "How many tiles are in this square? Which sum matches it?",
            None,
            right,
            wrong,
            rng,
            pic,
            f"{n} rows of {n} tiles: {n} × {n} = {n * n}, which is **{n}²**.",
            tags,
        )
    if cid.startswith("co_"):
        p = _fresh("co_read", rng, avoid)
        x, y = p["x"], p["y"]
        if x == y or x == -y:
            return None
        pic = {
            "type": "coord_grid",
            "mode": "static",
            "reveal": 0,
            "params": {"concept": "co_read", "x": x, "y": y, "_draw_point": True},
        }
        right = f"({minus(x)}, {minus(y)})"
        wrong = [
            f"({minus(y)}, {minus(x)})",
            f"({minus(-x)}, {minus(y)})",
            f"({minus(x)}, {minus(-y)})",
        ]
        tags = {
            wrong[0]: "which number comes first",
            wrong[1]: "left is negative",
            wrong[2]: "down is negative",
        }
        return _mcq(
            "picture",
            "co_read",
            "Which point is marked on the grid?",
            None,
            right,
            wrong,
            rng,
            pic,
            f"Across first: x = {minus(x)}. Then {'up' if y > 0 else 'down'}: y = {minus(y)}. So it's **{right}**.",
            tags,
        )
    return None


# ---------------------------------------------------------------- run it backwards
def reverse(cid: str, rng: random.Random, avoid: dict[str, Any] | None) -> dict[str, Any] | None:
    """A 'work it backwards' question (fill the box), so the child uses the idea in the other direction."""
    if cid in ("int_add", "int_diff", "int_order", "int_missing"):
        p = _fresh("int_add", rng, avoid)
        a, b = p["a"], p["b"]
        c = a + b
        right = minus(a)
        wrong = [minus(c + b), minus(-a), minus(b - c)]
        return _mcq(
            "reverse",
            "int_add",
            f"Fill the box: **☐ + {b} = {minus(c)}**",
            None,
            right,
            wrong,
            rng,
            None,
            f"Go backwards: start at {minus(c)} and move {b} **down**: {minus(c)} − {b} = **{right}**.",
            {wrong[0]: "which way to go back", wrong[1]: "the sign of the start"},
        )
    if cid in ("int_sub", "int_pattern"):
        p = _fresh("int_sub", rng, avoid)
        a, b = p["a"], p["b"]
        c = a - b
        right = str(b)
        wrong = [minus(-b), minus(a + c), minus(a - c + 1)]
        return _mcq(
            "reverse",
            "int_sub",
            f"Fill the box: **{minus(a)} − ☐ = {minus(c)}**",
            None,
            right,
            wrong,
            rng,
            None,
            f"From {minus(a)} down to {minus(c)} is **{b}** steps, so you took away {b}.",
            {wrong[0]: "which way 'down' goes"},
        )
    if cid in ("int_mul", "int_div"):
        p = _fresh("int_mul", rng, avoid)
        a, b = p["a"], p["b"]
        right = minus(a)
        wrong = [minus(-a), minus(a * b - b), minus(a * b + b)]
        return _mcq(
            "reverse",
            "int_mul",
            f"Fill the box: **☐ × {b} = {minus(a * b)}**",
            None,
            right,
            wrong,
            rng,
            None,
            f"Divide: {minus(a * b)} ÷ {b} = **{right}**. Check: {right} × {b} = {minus(a * b)}.",
            {wrong[0]: "the sign rule"},
        )
    if cid in ("sq_area", "sq_root", "sq_perfect", "sq_count", "sq_units", "sq_multiplier"):
        n = _fresh("sq_root", rng, avoid)["n"]
        right = str(n)
        wrong = [str(n * n // 2), str(n + 1), str(n * 2)]
        return _mcq(
            "reverse",
            "sq_root",
            f"A square is made of **{n * n} tiles**. How many tiles long is each side?",
            None,
            right,
            wrong,
            rng,
            None,
            f"√{n * n} = **{n}**, because {n} × {n} = {n * n}.",
            {wrong[0]: "what a square root undoes"},
        )
    if cid in ("sq_grow", "sq_oddsum"):
        n = rng.randint(4, 11)
        k = 2 * n + 1
        right = f"{n} by {n}"
        wrong = [f"{k // 2 + 1} by {k // 2 + 1}", f"{n - 1} by {n - 1}", f"{k} by {k}"]
        return _mcq(
            "reverse",
            "sq_grow",
            f"Growing a square by one row and one column added **{k} tiles**. What size was it before?",
            None,
            right,
            wrong,
            rng,
            None,
            f"Growing from n by n adds n + n + 1 tiles. {n} + {n} + 1 = {k}, so it was **{n} by {n}**.",
            {wrong[0]: "the corner tile"},
        )
    if cid.startswith("co_"):
        p = _fresh("co_mid", rng, avoid)
        x1, y1, mx, my = p["x1"], p["y1"], p["x"], p["y"]
        x2, y2 = 2 * mx - x1, 2 * my - y1
        right = f"({minus(x2)}, {minus(y2)})"
        wrong = [
            f"({minus(mx - x1)}, {minus(my - y1)})",
            f"({minus(mx + x1)}, {minus(my + y1)})",
            f"({minus(x1)}, {minus(y1)})",
        ]
        if len({right, *wrong}) < 4:
            return None
        return _mcq(
            "reverse",
            "co_mid",
            f"The midpoint of **A({minus(x1)}, {minus(y1)})** and **B** is **M({minus(mx)}, {minus(my)})**. Where is B?",
            None,
            right,
            wrong,
            rng,
            None,
            f"B is as far past M as A is before it: x = {br(mx)} + ({br(mx)} − {br(x1)}) = {minus(x2)}, "
            f"y = {br(my)} + ({br(my)} − {br(y1)}) = {minus(y2)}. So **{right}**.",
            {wrong[0]: "the halving step"},
        )
    return None


# ---------------------------------------------------------------- which is bigger?
def compare(grade: int, rng: random.Random) -> dict[str, Any]:
    """A 'which is bigger?' pair that tests the idea, not arithmetic (e.g. (−2)×(−6) vs (−2)×6)."""
    pairs = {
        7: [
            ("−7", "−2", "-7", "-2", "int_order"),
            ("−3 − 5", "−3 + 5", "-3-5", "-3+5", "int_add"),
            ("(−2) × (−6)", "(−2) × 6", "(-2)*(-6)", "(-2)*6", "int_mul"),
            ("5 − (−3)", "5 + 3", "5-(-3)", "5+3", "int_sub"),
            ("−10 ÷ 2", "−10 ÷ (−2)", "-10/2", "-10/(-2)", "int_div"),
        ],
        8: [
            ("6²", "5 × 7", "6**2", "5*7", "sq_area"),
            ("0.5²", "0.5", "0.5**2", "0.5", "sq_area"),
            ("√49 + √1", "√50", "sqrt(49)+sqrt(1)", "sqrt(50)", "sq_root"),
            ("10²", "2¹⁰", "10**2", "1024", "sq_area"),
            ("1 + 3 + 5 + 7 + 9", "5²", "1+3+5+7+9", "5**2", "sq_oddsum"),
            ("√(16 + 9)", "√16 + √9", "sqrt(16+9)", "sqrt(16)+sqrt(9)", "sq_root"),
        ],
        9: [
            (
                "distance from (−3, 0) to (4, 0)",
                "distance from (1, 0) to (6, 0)",
                "4-(-3)",
                "6-1",
                "co_dist",
            ),
            (
                "x of the midpoint of (−4, 1) and (8, 3)",
                "x of the midpoint of (0, 0) and (3, 5)",
                "(-4+8)/2",
                "(0+3)/2",
                "co_mid",
            ),
            (
                "distance from (0, −5) to (0, 2)",
                "distance from (0, 1) to (0, 7)",
                "2-(-5)",
                "7-1",
                "co_dist",
            ),
        ],
    }[grade]
    lhs, r, le, re_, idea = rng.choice(pairs)
    a: Any = safe_eval(le)  # the fixed sums above always evaluate
    b: Any = safe_eval(re_)
    right = lhs if a > b else r if b > a else "They are equal"
    return {
        "form": "compare",
        "idea": idea,
        "prompt": "Which is bigger?",
        "ask": f"**{lhs}**  or  **{r}**",
        "options": [lhs, r, "They are equal"],
        "_answer": right,
        "_why": f"{lhs} = {bank.dec(a)} and {r} = {bank.dec(b)}"
        + (", so they're equal." if a == b else f", so **{right}** is bigger."),
        "_tags": {},
    }


# ---------------------------------------------------------------- make your own
def invent(grade: int, rng: random.Random) -> dict[str, Any]:
    """A 'make your own' task (e.g. two negatives that add to −7); checked by check_invent."""
    if grade == 7:
        t = rng.choice([x for x in range(-9, 10) if x])
        kind = rng.choice(
            ["neg_sum", "two_neg"] if t <= -2 else ["neg_sum"]
        )  # two negative integers can't make −1
        if kind == "two_neg":
            return {
                "form": "invent",
                "idea": "int_add",
                "prompt": f"Make your own: write **two negative numbers that add up to {minus(t)}**.",
                "ask": "Type it like −2 + −5",
                "placeholder": "−2 + −5",
                "_check": ("two_neg", t),
                "_tags": {},
            }
        return {
            "form": "invent",
            "idea": "int_add",
            "prompt": f"Make your own: an **addition with at least one negative number** whose answer is **{minus(t)}**.",
            "ask": "Type it like −3 + 7",
            "placeholder": "−3 + 7",
            "_check": ("neg_sum", t),
            "_tags": {},
        }
    if grade == 8:
        lo = rng.choice([20, 30, 50, 60, 100, 130])
        hi = lo + rng.choice([25, 30, 40])
        if rng.random() < 0.5:
            return {
                "form": "invent",
                "idea": "sq_perfect",
                "prompt": f"Make your own: type a **perfect square between {lo} and {hi}**.",
                "ask": "Just the number",
                "placeholder": "a number",
                "_check": ("square_between", (lo, hi)),
                "_tags": {},
            }
        d = rng.choice([1, 4, 5, 6, 9])
        return {
            "form": "invent",
            "idea": "sq_units",
            "prompt": f"Make your own: type a **square number that ends in {d}**.",
            "ask": "Just the number",
            "placeholder": "a number",
            "_check": ("square_ends", d),
            "_tags": {},
        }
    q = rng.choice([1, 2, 3, 4])
    if rng.random() < 0.5:
        return {
            "form": "invent",
            "idea": "co_quadrant",
            "prompt": f"Make your own: type a **point in quadrant {['I', 'II', 'III', 'IV'][q - 1]}**.",
            "ask": "Type it like (−3, 5)",
            "placeholder": "(x, y)",
            "_check": ("quadrant", q),
            "_tags": {},
        }
    mx, my = rng.randint(-4, 4), rng.randint(-4, 4)
    return {
        "form": "invent",
        "idea": "co_mid",
        "prompt": f"Make your own: type **two points whose midpoint is ({minus(mx)}, {minus(my)})**.",
        "ask": "Type them like (1, 2) and (3, 4)",
        "placeholder": "(a, b) and (c, d)",
        "_check": ("midpoint", (mx, my)),
        "_tags": {},
    }


NUM = r"[-−]?\d+(?:\.\d+)?"


def _nums(text: str) -> list[int]:
    return [int(float(x.replace("−", "-"))) for x in re.findall(NUM, text.replace("−", "-"))]


def example_for(spec: tuple[str, Any]) -> str:
    """One answer that works, shown when the child skips a 'make your own'."""
    kind, arg = spec
    if kind == "neg_sum":
        return f"−3 + {arg + 3}" if arg + 3 >= 0 else f"−3 + ({minus(arg + 3)})"
    if kind == "two_neg":
        return f"−1 + ({minus(arg + 1)})"
    if kind == "square_between":
        lo, hi = arg
        n = next(k * k for k in range(1, 40) if lo < k * k < hi)
        return f"{n} = {math.isqrt(n)} × {math.isqrt(n)}"
    if kind == "square_ends":
        k = next(k for k in range(1, 20) if (k * k) % 10 == arg)
        return f"{k * k} = {k}²"
    if kind == "quadrant":
        quadrants = ["(3, 2)", "(−3, 2)", "(−3, −2)", "(3, −2)"]
        point: str = quadrants[arg - 1]
        return point
    if kind == "midpoint":
        mx, my = arg
        return f"({minus(mx - 2)}, {minus(my - 1)}) and ({minus(mx + 2)}, {minus(my + 1)})"
    return ""


def check_invent(spec: tuple[str, Any], text: str) -> tuple[bool, str]:
    """Checks a child's own invented example against the task; returns (ok, why)."""
    kind, arg = spec
    t = (text or "").replace("−", "-").replace("–", "-").replace("+-", "+ -").strip()
    if kind in ("neg_sum", "two_neg"):
        expr = re.sub(r"\s+", "", t)
        expr = re.sub(r"(?<=[+\-])(-\d+)", r"(\1)", expr)  # 2+-5 → 2+(-5)
        v = safe_eval(expr) if re.fullmatch(r"[\d+\-().]+", expr) else None
        nums = _nums(t)
        if v is None or not nums:
            return False, "Write it as a sum, like −3 + 7."
        if "+" not in expr.lstrip("-"):
            return False, "Make it an addition: two numbers joined by +."
        if kind == "two_neg" and not (len(nums) >= 2 and all(n < 0 for n in nums)):
            return False, f"Both numbers need to be negative. Your sum is {bank.dec(v)}."
        if kind == "neg_sum" and not any(n < 0 for n in nums):
            return False, "Use at least one negative number."
        if v != arg:
            return False, f"Close! Your sum makes **{bank.dec(v)}**, not {minus(arg)}. Try again."
        return True, f"Yes! {text.strip()} = {minus(arg)}. ✅"
    if kind == "square_between":
        lo, hi = arg
        ns = _nums(t)
        if not ns:
            return False, "Type one number."
        n = ns[0]
        if not (lo < n < hi):
            return False, f"{n} isn't between {lo} and {hi}."
        if math.isqrt(n) ** 2 != n:
            return (
                False,
                f"{n} isn't a perfect square: {math.isqrt(n)}² = {math.isqrt(n) ** 2} and {math.isqrt(n) + 1}² = {(math.isqrt(n) + 1) ** 2}.",
            )
        return True, f"Yes! {n} = {math.isqrt(n)} × {math.isqrt(n)}. ✅"
    if kind == "square_ends":
        ns = _nums(t)
        if not ns:
            return False, "Type one number."
        n = ns[0]
        if math.isqrt(abs(n)) ** 2 != abs(n):
            return False, f"{n} isn't a square number."
        if abs(n) % 10 != arg:
            return False, f"{n} is a square, but it ends in {abs(n) % 10}, not {arg}."
        return True, f"Yes! {n} = {math.isqrt(n)}², and it ends in {arg}. ✅"
    if kind == "quadrant":
        ns = _nums(t)
        if len(ns) < 2:
            return False, "Type a point like (−3, 5)."
        x, y = ns[0], ns[1]
        q = (
            1
            if x > 0 and y > 0
            else 2
            if x < 0 < y
            else 3
            if x < 0 and y < 0
            else 4
            if x > 0 > y
            else 0
        )
        if q == 0:
            return False, f"({x}, {y}) is on an axis, so it isn't in any quadrant."
        if q != arg:
            return (
                False,
                f"({minus(x)}, {minus(y)}) is in quadrant {['I', 'II', 'III', 'IV'][q - 1]}. Check the signs: quadrant {['I', 'II', 'III', 'IV'][arg - 1]} is {['(+, +)', '(−, +)', '(−, −)', '(+, −)'][arg - 1]}.",
            )
        return (
            True,
            f"Yes! ({minus(x)}, {minus(y)}) is in quadrant {['I', 'II', 'III', 'IV'][q - 1]}. ✅",
        )
    if kind == "midpoint":
        ns = _nums(t)
        if len(ns) < 4:
            return False, "Type two points, like (1, 2) and (3, 4)."
        a, b, c, d = ns[:4]
        mx, my = arg
        if (a + c, b + d) != (2 * mx, 2 * my):
            return (
                False,
                f"Their midpoint is ({bank.dec((a + c) / 2)}, {bank.dec((b + d) / 2)}), not ({minus(mx)}, {minus(my)}).",
            )
        if (a, b) == (c, d):
            return False, "Those are the same point twice: pick two different points."
        return True, f"Yes! ({a} + {c}) ÷ 2 = {minus(mx)} and ({b} + {d}) ÷ 2 = {minus(my)}. ✅"
    return False, "Hmm, I couldn't check that one."


# ---------------------------------------------------------------- shared
def _mcq(
    form: str,
    idea: str,
    prompt: str,
    ask: str | None,
    right: str,
    wrong: list[str],
    rng: random.Random,
    pic: dict[str, Any] | None,
    why: str,
    tags: dict[str, str],
) -> dict[str, Any] | None:
    opts = list(dict.fromkeys([right] + [w for w in wrong if w != right]))[:4]
    if len(opts) < 3:
        return None
    rng.shuffle(opts)
    return {
        "form": form,
        "idea": idea,
        "prompt": prompt,
        "ask": ask,
        "options": opts,
        "_answer": right,
        "_why": why,
        "_picture_q": pic,
        "_tags": {k: v for k, v in tags.items() if k != right},
    }


def public(item: dict[str, Any]) -> dict[str, Any]:
    """What the screen gets: never the answer."""
    out = {k: v for k, v in item.items() if not k.startswith("_")}
    if item.get("_picture_q"):
        out["picture"] = item["_picture_q"]
    out["label"] = LABEL[item["form"]]
    return out


def build(
    grade: int,
    here: str | None,
    own: dict[str, Any] | None,
    prefer: list[str],
    rng: random.Random,
    n: int = 5,
    forms: list[str] | None = None,
    want: str | None = None,
) -> list[dict[str, Any]]:
    """n questions of different kinds about this class's ideas, favouring the idea on screen and the ideas the child
    has mixed up before. Never the child's own problem."""
    fam = FAMILY.get(grade, FAMILY[8])
    ideas = list(
        dict.fromkeys(
            ([here] if here in fam else [])
            + [x for x in prefer if x in fam]
            + rng.sample(fam, len(fam))
        )
    )
    order = forms or ["tricky", "mistake", "picture", rng.choice(["reverse", "compare"]), "invent"]
    used: set[str] = set()
    items: list[dict[str, Any]] = []
    for i, form in enumerate(order[:n]):
        item = None
        for idea in ideas[i % 3 :] + ideas[: i % 3]:
            avoid = own if idea == here else None
            if form == "tricky":
                item = tricky(grade, rng, [idea] + prefer, used)
            elif form == "mistake":
                item = mistake(idea, rng, avoid, want if idea == here else None)
            elif form == "picture":
                item = picture(idea, rng, avoid)
            elif form == "reverse":
                item = reverse(idea, rng, avoid)
            elif form == "compare":
                item = compare(grade, rng)
            elif form == "invent":
                item = invent(grade, rng)
            elif form == "whatif":
                item = whatif(idea, rng, avoid)
            if item:
                break
        if not item:
            item = compare(grade, rng)
        item["id"] = uuid.uuid4().hex[:8]
        items.append(item)
    return items


def mark(item: dict[str, Any], answer: Any, part: str = "main") -> dict[str, Any]:
    """Mark one answer. Spot-the-mistake has two parts: the line, then what went wrong."""
    form = item["form"]
    if form == "mistake":
        if part == "line":
            want = item["_line"]
            got: str | int = (
                "none"
                if str(answer).lower() in ("none", "no mistake")
                else (int(answer) if str(answer).lstrip("-").isdigit() else -1)
            )
            ok = got == want
            if want == "none":
                return {
                    "ok": ok,
                    "done": True,
                    "why": item["_why"] if ok else "Look again: every line is right this time. 🙂",
                    "correct_line": "none",
                }
            if ok:
                return {
                    "ok": True,
                    "done": False,
                    "next": {
                        "ask": "Yes, that's the line! What went wrong there?",
                        "options": item["_reasons"],
                    },
                    "why": "That's the line!",
                    "correct_line": want,
                }
            return {
                "ok": False,
                "done": False,
                "next": {
                    "ask": f"Not quite: the mistake is on **line {want + 1}**. What went wrong there?",
                    "options": item["_reasons"],
                },
                "why": "",
                "correct_line": want,
            }
        ok = str(answer) == item["_reason"]
        return {
            "ok": ok,
            "done": True,
            "why": f"The mix-up was **{item['_reason']}**. {item['_why']}. The answer is **{item['_fix']}**.",
            "tag": None if ok else item["_reason"],
        }
    if form == "invent":
        if str(answer) == "__skip__":
            return {
                "ok": False,
                "done": True,
                "why": f"Here's one that works: **{example_for(item['_check'])}**. There are lots of others!",
            }
        ok, why = check_invent(item["_check"], str(answer))
        return {"ok": ok, "done": ok, "why": why, "retry": not ok}
    ok = str(answer) == item["_answer"]
    out: dict[str, Any] = {
        "ok": ok,
        "done": True,
        "answer": item["_answer"],
        "why": item["_why"],
        "tag": item.get("_tags", {}).get(str(answer)) if not ok else None,
    }
    if item.get("_picture"):
        out["picture"] = item["_picture"]
    return out


def summary(items: list[dict[str, Any]], results: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """By IDEA, not by score: which ideas are solid, which need another look, and which mix-ups showed up."""
    by: dict[str, list[bool]] = {}
    mixups: list[str] = []
    for it in items:
        r = results.get(it["id"])
        if not r:
            continue
        by.setdefault(it["idea"], []).append(bool(r.get("ok")))
        if r.get("tag"):
            mixups.append(r["tag"])
    solid = [TITLES.get(k, k) for k, v in by.items() if all(v)]
    again = [TITLES.get(k, k) for k, v in by.items() if not all(v)]
    right = sum(1 for it in items if results.get(it["id"], {}).get("ok"))
    return {
        "right": right,
        "total": len(items),
        "solid": solid,
        "again": again,
        "mixups": list(dict.fromkeys(mixups)),
        "ideas_again": [k for k, v in by.items() if not all(v)],
    }
