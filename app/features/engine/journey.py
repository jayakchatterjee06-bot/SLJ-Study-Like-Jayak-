"""Concept journeys: build the IDEA before the problem, and give more insight after it.

Before a problem (first time a kind of question opens):
  🎣 hook (a real question from the child's world, they guess) → 🧱 build it small with their hands → 🏷 name it →
  🔭 real-life lenses (each shows a DIFFERENT side of the idea; the child picks) → 💥 back to the hook → their problem.
  New kinds inside a topic get a short version: an analogy, one thing to notice, the rule.
After a solve: 💡 2–3 insights made from the child's OWN numbers (now that they've solved it), and once, where it's used.

Every number comes from the engine; none is the answer to the child's problem on screen. Words live in
content/math/journeys.yaml so teachers can edit them.

Ported from Quest Companion v68.3 (backend/app/journey.py)."""

from __future__ import annotations

import random
import re
from functools import lru_cache
from typing import Any

from app.features.engine.yaml_io import CONTENT_DIR, load

FILE = CONTENT_DIR / "math" / "journeys.yaml"


@lru_cache
def _text() -> dict[str, Any]:
    data: dict[str, Any] = load(FILE)
    return data


def has(cid: str) -> bool:
    return cid in _text().get("journeys", {})


# the child's own answer while a journey is being built (never even as a wrong option)
_AVOID: set[str] = set()


def _opts(right: Any, wrong: list[Any], rng: random.Random) -> list[str]:
    out = list(
        dict.fromkeys(
            [str(right)] + [str(w) for w in wrong if str(w) != str(right) and str(w) not in _AVOID]
        )
    )[:3]
    rng.shuffle(out)
    return out


def _pick(rng: random.Random, pool: list[int], bad: set[int]) -> int:
    ok = [x for x in pool if x not in bad]
    return rng.choice(ok or pool)


def _fill(t: str, **kw: Any) -> str:
    return t.format(**kw)


def _tiles(
    n: int,
    emoji: str = "🟦",
    quads: bool = False,
    cols: int | None = None,
    hide: bool = False,
    left: int = 0,
) -> dict[str, Any]:
    """left = tiles that don't fit the square (drawn apart, in another colour): 'can N tiles make a square?'"""
    return {
        "kind": "grid",
        "rows": n,
        "cols": cols or n,
        "emoji": emoji,
        "quads": quads,
        "hide_count": hide,
        **({"left": left} if left else {}),
    }


def can_square(n: int, avoid: set[str] | None = None) -> dict[str, Any]:
    """The picture and hint for 'Can n tiles make a full square?': all n tiles, the biggest square they make, and the rest.
    The hint never names a number in `avoid` (the child's own problem: its numbers and its answer)."""
    lo = int(n**0.5)
    hi = lo + 1
    pic = _tiles(lo, left=n - lo * lo, hide=True)
    near = [str(lo * lo), str(hi * hi), str(lo), str(hi)]
    if lo * lo != n and not (set(near) & (avoid or set())):
        hint = (
            f"Try the squares near **{n}**: {lo} × {lo} = {lo * lo} and {hi} × {hi} = {hi * hi}. Is **{n}** one of them? "
            "The picture shows all the tiles: the biggest square they make, and any left over."
        )
    else:
        hint = (
            f"Try numbers times themselves: 1 × 1, 2 × 2, 3 × 3… Does one of them make exactly **{n}**? "
            "The picture shows all the tiles: the biggest square they make, and any left over."
        )
    return {"pic": pic, "hint": hint}


# ------------------------------------------------------------------ before the problem
def build(
    cid: str,
    own: dict[str, Any] | None,
    own_answer: Any,
    world: str,
    rng: random.Random,
    start: str | None = None,
) -> dict[str, Any] | None:
    """The journey for this kind of question. `own` = the child's problem (never answered here)."""
    J = _text()["journeys"].get(cid)
    if not J:
        return None
    bad = {own_answer} if isinstance(own_answer, int) else set()
    _AVOID.clear()
    _AVOID.update(str(x) for x in bad)
    own_n = (own or {}).get("n") or (own or {}).get("r")
    steps: list[dict[str, Any]] = []
    if cid == "sq_area":
        hooks = J["hooks"]
        h = hooks.get(world) or hooks["default"]

        def clash(x: int) -> bool:
            return bool({x, 2 * x, x * x, 4 * x * x} & (bad | ({own_n} if own_n else set())))

        s = next((x for x in h.get("sides", [h["side"]]) if not clash(x)), None)
        if s is None:  # every size of this world's hook clashes: the default world's
            h = hooks["default"]
            s = next((x for x in h.get("sides", [h["side"]]) if not clash(x)), h["side"])
        steps.append(
            {
                "type": "hook",
                "title": "🎣 A real question first",
                "text": _fill(h["text"], s=s, s2=2 * s),
                "emoji": h["emoji"],
                "ask": h["ask"],
                "options": ["2 times", "3 times", "4 times"],
                "answer": "4 times",
                "after": "Hold that thought! 🤔 We'll come back to it in two minutes.",
            }
        )
        builds: list[dict[str, Any]] = []
        for k in (1, 2, 3):
            builds.append(
                {
                    "n": k,
                    "ask": f"A square **{k} tile{'s' if k > 1 else ''} wide** and **{k} tall**. How many tiles?",
                    "options": _opts(k * k, [2 * k, 4 * k, k + 1, k * k + 1], rng),
                    "answer": str(k * k),
                    "pic": _tiles(k, hide=True),
                }
            )
        p = next(x for x in (4, 5, 6, 7) if x != own_n and x * x not in bad)
        steps.append(
            {
                "type": "build",
                "title": "🧱 Build it small",
                "text": J["build_intro"],
                "builds": builds,
                "predict": {
                    "n": p,
                    "ask": f"Now **predict** before you see it: a **{p} by {p}** square. How many tiles?",
                    "options": _opts(p * p, [2 * p, 4 * p, p * p - p, p * p + 1], rng),
                    "answer": str(p * p),
                    "pic": _tiles(p),
                },
                "notice": J["build_notice"],
            }
        )
        steps.append(
            {
                "type": "name",
                "title": "🏷 Now it gets a name",
                "text": J["name"],
                "lines": [f"{k} × {k} = **{k * k}**, written {k}²" for k in (1, 2, 3)]
                + [f"{p} × {p} = **{p * p}**, written {p}²"],
                "analogy": J["analogy"],
            }
        )
        steps.append(
            {
                "type": "lenses",
                "title": "🔭 One idea, many places",
                "text": J["lens_intro"],
                "pick": 2,
                "lenses": _lenses(J["lenses"], own_n, bad, rng),
            }
        )
        steps.append(
            {
                "type": "payoff",
                "title": "💥 Back to the real question",
                "text": _fill(h["text"], s=s, s2=2 * s),
                "ask": h["ask"],
                "answer": "4 times",
                "why": _fill(h["payoff"], s=s, s2=2 * s, a=s * s, b=4 * s * s),
                "pic": _tiles(2 * s if 2 * s <= 8 else 4, quads=True),
            }
        )  # the hook's own sizes when they fit
    elif cid == "sq_units":
        u = next(d for d in (2, 3, 8, 7) if not own_n or own_n % 10 != d)
        nums = [10 + u, 20 + u, 30 + u]
        last = u * u % 10
        steps.append(
            {"type": "analogy", "title": "🚗 Think of a car's meter", "text": J["analogy"]}
        )
        steps.append(
            {
                "type": "notice",
                "title": "👀 Notice something",
                "text": "Three squares, worked out in full:",
                "lines": [f"{n}² = {n * n}" for n in nums],
                "ask": "What do you notice about the **last digits**?",
                "options": _opts(
                    f"They all end in {last}", ["They get bigger", "There's no pattern"], rng
                ),
                "answer": f"They all end in {last}",
                "why": _fill(J["notice_why"], u=u, uu=u * u, last=last),
            }
        )
        steps.append(
            {"type": "name", "title": "🏷 The rule", "text": J["name"], "lines": [], "analogy": ""}
        )
    elif cid == "sq_perfect":
        own_nums = {(own or {}).get(k) for k in ("a", "b", "c")} | bad

        def safe_no(
            x: int,
        ) -> bool:  # its neighbouring squares must not be numbers in the child's problem either
            lo = int(x**0.5)
            return (
                x not in own_nums
                and lo * lo not in own_nums
                and (lo + 1) ** 2 not in own_nums
                and lo * lo != x
            )

        yes = 9 if 9 not in own_nums else 4
        no = next((x for x in [8, 10, 12, 15, 6, 7, 5, 3, 2, 11, 13, 14] if safe_no(x)), 3)
        steps.append({"type": "analogy", "title": "🥚 Think of an egg tray", "text": J["analogy"]})
        steps.append(
            {
                "type": "try",
                "title": "🧱 Can it make a square?",
                "items": [
                    {
                        "ask": f"Can **{no} tiles** make a full square, with none left over?",
                        "options": ["Yes", "No"],
                        "answer": "No",
                        "why": _fill(
                            J["no_why"],
                            n=no,
                            lo=int(no**0.5),
                            lo2=int(no**0.5) ** 2,
                            left=no - int(no**0.5) ** 2,
                            hi=int(no**0.5) + 1,
                            hi2=(int(no**0.5) + 1) ** 2,
                        ),
                        **can_square(no, {str(x) for x in own_nums}),
                    },
                    {
                        "ask": f"Can **{yes} tiles** make a full square?",
                        "options": ["Yes", "No"],
                        "answer": "Yes",
                        "why": f"Yes: **{int(yes**0.5)} × {int(yes**0.5)} = {yes}**. A number of tiles that fills a square exactly is called a **perfect square**.",
                        **can_square(yes, {str(x) for x in own_nums}),
                    },
                ],
            }
        )
        steps.append(
            {
                "type": "name",
                "title": "🏷 The rule",
                "text": J["name"],
                "lines": ["1 = 1 × 1", "4 = 2 × 2", "9 = 3 × 3", "…"],
                "analogy": "",
            }
        )
    order = [s["type"] for s in steps]
    first = order.index(start) if start in order else 0
    steps = steps[first:]
    if first:  # started part-way ('where is it used?'): no hook to come back to
        steps = [x for x in steps if x["type"] != "payoff"]
        used = _text().get("used", {}).get(cid)
        if used:
            steps.append({"type": "used", "title": "🌍 Where it's used", "text": used})
    return {
        "id": rng.randrange(1 << 30),
        "cid": cid,
        "title": J["title"] if not first else "Where squaring shows up",
        "minutes": J.get("minutes", 1) if not first else 1,
        "steps": steps,
        "go": J["go"].replace("Now your problem", "Back to my problem") if first else J["go"],
    }


def _lenses(
    L: list[dict[str, Any]], own_n: int | None, bad: set[int], rng: random.Random
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    taken = {own_n} if own_n else set()
    for lz in L:
        lid = lz["id"]
        if lid == "growing":
            s = 3
            right, wrong = "4", ["2", "3", "6"]
            q = {"s": s, "s2": 2 * s}
            pic = _tiles(2 * s, quads=True)
        elif lid == "backwards":
            k = _pick(rng, [5, 6, 7, 8, 9], taken | {x for x in range(1, 40) if x * x in bad})
            taken.add(k)
            right, wrong = str(k), [str(k * k // 2), str(2 * k), str(k + 2), str(k + 3)]
            q = {"N": k * k}
            pic = None
        else:
            pool = {"arrange": [6, 7, 8, 9], "area": [4, 5, 6, 7, 8], "screens": [8, 10, 12]}[lid]
            k = _pick(rng, pool, taken | {x for x in range(1, 40) if x * x in bad})
            taken.add(k)
            right, wrong = str(k * k), [str(2 * k), str(4 * k), str(k * k + k), str(k * k - k)]
            q = {"k": k}
            pic = _tiles(k, emoji=lz.get("tile", "🟦"), hide=True)
        out.append(
            {
                "id": lid,
                "emoji": lz["emoji"],
                "title": lz["title"],
                "facet": lz["facet"],
                "text": lz["text"].format(**q),
                "ask": lz["ask"].format(**q),
                "options": _opts(right, wrong, rng),
                "answer": right,
                "why": lz["why"].format(**q, a=right),
                "pic": pic,
            }
        )
    return out


def lead_in(cid: str, k: int) -> str | None:
    """A one-line analogy before every later problem of this kind (a different one each time)."""
    lines = _text().get("lead_ins", {}).get(cid) or []
    return lines[k % len(lines)] if lines else None


# ------------------------------------------------------------------ after the problem
def insights(
    cid: str, p: dict[str, Any], rng: random.Random, hide: Any = None, first: bool = False
) -> dict[str, Any] | None:
    """More about the problem the child just SOLVED, from its own numbers. Anything that would show the NEXT problem's
    answer (`hide`) is left out."""
    T = _text()
    items: list[str] = []
    if cid == "sq_area":
        n = p["n"]
        N = n * n
        odd = (
            " + ".join(str(2 * i + 1) for i in range(n))
            if n <= 7
            else f"1 + 3 + 5 + … + {2 * n - 1}"
        )
        items = [
            f"🪜 **Odd-number staircase:** {odd} = **{N}**. Every square is a sum of odd numbers: each bigger square adds an "
            f"L-shape (one more row, one more column and the corner).",
            f"✖️ **Double the side:** a {2 * n} by {2 * n} square has **{4 * N}** tiles, that's **4 times** {N}, not 2 times.",
            f"➕ **The next square:** {n + 1}² = {N} + {n} + {n} + 1 = **{(n + 1) ** 2}**. Add one row, one column and a corner.",
            f"🔚 **{N} ends in {N % 10}** because {n} ends in {n % 10}, and {n % 10} × {n % 10} = {(n % 10) ** 2}. "
            f"Only the last digit ever decides the last digit of a square.",
        ]
    elif cid == "sq_units":
        n = p["n"]
        N, u = n * n, n % 10
        items = [
            f"🔍 **The whole thing:** {n}² = **{N}**, and yes, it ends in {N % 10}. You found that without the big multiplication!",
            "🚫 **Squares only end in 0, 1, 4, 5, 6 or 9.** So a number ending in 2, 3, 7 or 8 can never be a perfect square: "
            "a quick way to rule numbers out.",
        ]
        if u not in (0, 5):
            items.append(
                f"🔁 **Twin digits:** {u} and {10 - u} give the same last digit: {u}² = {u * u} and {10 - u}² = {(10 - u) ** 2}."
            )
    elif cid == "sq_perfect":
        r = p["r"]
        sq = r * r
        other = next((x for x in (p["a"], p["b"], p["c"]) if x != sq), None)
        items = [
            f"📏 **Squares spread out:** between {r}² = {sq} and {r + 1}² = {(r + 1) ** 2} there are **{2 * r}** numbers that are "
            f"not squares. The gaps grow: 3, 5, 7, 9… (the odd numbers again!)."
        ]
        if other:
            lo = int(other**0.5)
            items.append(
                f"🟩 **{sq} tiles make a {r} by {r} square** with none left over. {other} tiles would make a {lo} by {lo} square "
                f"and leave **{other - lo * lo}** spare."
            )
        items.append(
            "🚫 **Quick test:** a number ending in 2, 3, 7 or 8 is never a perfect square."
        )
    else:
        return None
    if hide is not None and str(hide).lstrip("-").isdigit():
        h = str(hide)
        items = [
            x
            for x in items
            if not re.search(rf"(?<![\d.]){re.escape(h)}(?!\d|\.\d)", re.sub(r"\*+", "", x))
        ]
    if not items:  # everything mentioned the next answer: a number-free insight instead
        items = [
            {
                "sq_area": "✖️ **Double the side, four times the tiles:** twice as many rows *and* twice as many in each row.",
                "sq_units": "🚫 **A square never ends in 2, 3, 7 or 8:** a quick way to rule numbers out.",
                "sq_perfect": "📏 **Squares spread out as they grow:** the gaps between them get bigger every time.",
            }[cid]
        ]
    pick = (
        items[:1] + rng.sample(items[1:], min(1, len(items) - 1))
        if cid != "sq_area"
        else rng.sample(items, min(2, len(items)))
    )
    out = {"title": "💡 More about the one you just solved", "items": pick}
    if first and T.get("used", {}).get(cid):
        out["used"] = T["used"][cid]
    return out


# ------------------------------------------------------------------ help DURING the idea-builder (v56)
WHY = {
    "sq_area": "A square has the **same number of rows as tiles in each row**. So rows × tiles-in-a-row counts every tile exactly once: "
    "that's **n × n**, written **n²**.",
    "sq_units": "When you multiply, only the **last digits** can make the last digit of the answer: the tens and hundreds always land "
    "further left. So the last digit of a square comes from squaring just the last digit.",
    "sq_perfect": "A **perfect square** is a number of tiles that fills a square exactly, with none left over: some whole number × itself "
    "(1, 4, 9, 16, 25…).",
}


def hint_for(q: dict[str, Any] | None) -> str:
    """A nudge for the mini question on screen: the method, never its answer."""
    q = q or {}
    if q.get("hint"):
        hint: str = q["hint"]
        return hint
    pic = q.get("pic") or {}
    if pic.get("kind") == "grid" and not pic.get("quads"):
        r, c = pic.get("rows"), pic.get("cols")
        if r == 1 and c == 1:
            return "Look at the picture: how many tiles can you see? Count them one by one."
        return f"Count **one row**: {c} tiles. Now count **the rows**: {r} rows. {r} rows of {c}: how many tiles altogether?"
    if pic.get("quads"):
        return "Count the small squares inside the big one. The lines split it up."
    wrong = [o for o in (q.get("options") or []) if o != q.get("answer")]
    if len(wrong) >= 2:
        return f"Here's a clue: it's **not {wrong[0]}**. Look again at the numbers."
    return "Read it again slowly, and look at the picture or the worked lines above it."


def extra_example(
    cid: str, ctx: dict[str, Any], own: dict[str, Any] | None, own_answer: Any, rng: random.Random
) -> dict[str, Any] | None:
    """One more small example of the SAME idea (never the child's numbers or answer)."""
    bad = {str(own_answer)}
    own_n = (own or {}).get("n") or (own or {}).get("r")
    seen = {(ctx.get("q") or {}).get("n"), own_n}
    _AVOID.clear()
    _AVOID.update(bad)
    if cid == "sq_units":
        for _ in range(40):
            u = rng.choice([2, 3, 4, 7, 8, 9])
            m = 10 * rng.randint(1, 4) + u
            last = u * u % 10
            if str(last) not in bad and m != own_n:
                return {
                    "ask": f"What is the **last digit** of **{m}²**?",
                    "options": _opts(last, [u, 2 * u % 10, (u + 1) % 10], rng),
                    "answer": str(last),
                    "why": f"Square just the last digit: {u} × {u} = {u * u}, which ends in **{last}**. (In full, {m}² = {m * m}.)",
                }
        return None
    if cid == "sq_perfect":
        own_nums = {str((own or {}).get(k)) for k in ("a", "b", "c")} | bad
        x = next(
            (
                v
                for v in rng.sample([5, 6, 7, 8, 10, 11, 12, 13, 14, 15], 10)
                if not {str(v), str(int(v**0.5) ** 2), str((int(v**0.5) + 1) ** 2)} & own_nums
            ),
            None,
        )
        if x is None:
            return None
        lo = int(x**0.5)
        return {
            "ask": f"Can **{x} tiles** make a full square, with none left over?",
            "options": ["Yes", "No"],
            "answer": "No",
            "why": f"{lo} × {lo} = {lo * lo} and {lo + 1} × {lo + 1} = {(lo + 1) ** 2}. {x} is in between, so **no**.",
            **can_square(x, own_nums),
        }
    for k in rng.sample([2, 3, 4, 5, 6], 5):
        if k not in seen and str(k * k) not in bad:
            return {
                "n": k,
                "ask": f"One more: a square **{k} tiles wide** and **{k} tall**. How many tiles?",
                "options": _opts(k * k, [2 * k, 4 * k, k * k + 1, k + k + 1], rng),
                "answer": str(k * k),
                "pic": _tiles(k, hide=True),
            }
    return None
