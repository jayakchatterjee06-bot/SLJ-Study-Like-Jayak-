"""The Idea lab: higher ideas a child can build and explore, usually because they ASKED about them
("is there a pattern in cubes?"). Each idea is ONE entry in IDEAS:

    id, title, grades        which classes it stretches (shown as the 'stretch' layer in curriculum.py)
    detect                   recognises a question about it (regex or a function); `examples` are phrases it must catch
    visual, defaults         which interactive picture the frontend shows (frontend/src/explore/), and its starting numbers
    facts(params)            what the picture shows right now, worked out by the engine (lines of text)
    answer(text, params)     the engine's own answer to a question about the idea → (words, new params) or None
    tries                    makers of try-it questions (formats.py items: marked on the server, with a reason)
    suggest                  questions a child might ask next (chips in the lab's chat)
    context                  what GPT is told about the idea (live mode); the engine still checks numbers

To add an idea: write one Idea(...) below, add its picture to frontend/src/explore/Explorers.tsx, and run the tests:
curriculum.audit() lists anything missing. Nothing else needs to change.

Ported from Quest Companion v68.3 (backend/app/explore.py).
"""

from __future__ import annotations

import math
import random
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.features.engine import formats
from app.features.engine.formats import MINUS, _new, m

NUM = re.compile(r"(?<![\w.])[-−]?\d+(?:\.\d+)?")


def nums(text: str) -> list[float]:
    out: list[float] = []
    for x in NUM.findall(text or ""):
        v = float(x.replace("−", "-"))
        out.append(int(v) if v.is_integer() else v)
    return out


def _is_cube(n: int) -> int | None:
    if n < 0:
        r = _is_cube(-n)
        return -r if r is not None else None
    near: int = round(n ** (1 / 3))
    for c in (near - 1, near, near + 1):
        if c >= 0 and c**3 == n:
            return c
    return None


@dataclass
class Idea:
    id: str
    title: str
    grades: list[int]
    blurb: str
    visual: str
    defaults: dict[str, Any]
    detect: Callable[[str], bool]
    facts: Callable[[dict[str, Any]], list[str]]
    answer: Callable[[str, dict[str, Any]], tuple[str, dict[str, Any] | None] | None]
    tries: list[Callable[[random.Random], dict[str, Any] | None]]
    suggest: list[str]
    examples: list[str]
    context: str
    links: list[str] = field(default_factory=list)


def _rx(pattern: str) -> Callable[[str], bool]:
    r = re.compile(pattern, re.I)
    return lambda t: bool(r.search(t or ""))


def _item(fmt: str, idea: str, prompt: str, answer: Any, why: str, **kw: Any) -> dict[str, Any]:
    it = _new(fmt, idea, prompt, _answer=answer, _why=why, **kw)
    it["tag"] = IDEA_TAG.get(idea, it.get("tag"))
    return it


IDEA_TAG: dict[str, str] = {}

# ================================================================ cubes and cube roots (Class 8: "A Square and a Cube")
CUBE_LAST = {d: d**3 % 10 for d in range(10)}


def cube_facts(p: dict[str, Any]) -> list[str]:
    n = int(p.get("n", 3))
    return [
        f"{n} × {n} × {n} = **{n**3}** small cubes",
        f"{n} layers, each {n} × {n} = {n * n}",
        f"A square of side {n} needs {n * n} tiles; a cube of side {n} needs {n**3} blocks",
    ]


def cube_answer(text: str, p: dict[str, Any]) -> tuple[str, dict[str, Any] | None] | None:
    t = (text or "").lower()
    ns = [int(x) for x in nums(t) if isinstance(x, int)]
    if re.search(r"1729|ramanujan|taxi", t):
        return (
            "**1729** is the smallest number you can write as the sum of two cubes in **two** ways: "
            "1³ + 12³ = 1 + 1728 and 9³ + 10³ = 729 + 1000. Ramanujan spotted it from a taxi number!",
            None,
        )
    if re.search(r"cube root|∛", t) and ns:
        N = ns[-1]
        r = _is_cube(N)
        if r is not None:
            return (
                f"∛{m(N)} = **{m(r)}**, because {m(r)} × {m(r)} × {m(r)} = {m(N)}.",
                {"n": abs(r)} if 1 <= abs(r) <= 10 else None,
            )
        lo = int(math.floor(abs(N) ** (1 / 3)))
        return (
            f"{m(N)} isn't a perfect cube: {lo}³ = {lo**3} and {lo + 1}³ = {(lo + 1) ** 3}, so ∛{m(N)} is between "
            f"{lo} and {lo + 1} (about {abs(N) ** (1 / 3):.2f}).",
            None,
        )
    of = re.search(r"cube of\s*(-?\d+)|(-?\d+)\s*(?:cubed|\^ ?3|³)", t)
    if of:  # "what is the cube of 7?", "7 cubed": work it out (checked before "is … cube")
        n = int(of.group(1) or of.group(2))
        other = [x for x in ns if x != n]
        if re.match(r"\s*is\b", t) and other:  # "is 343 the cube of 7?"
            return (
                (
                    f"Yes! {m(n)}³ = **{m(n**3)}**."
                    if other[0] == n**3
                    else f"No: {m(n)}³ = {m(n)} × {m(n)} × {m(n)} = **{m(n**3)}**, not {m(other[0])}."
                ),
                {"n": n} if 1 <= n <= 10 else None,
            )
        return (
            f"{m(n)}³ = {m(n)} × {m(n)} × {m(n)} = **{m(n**3)}**."
            + (" Look: the picture builds it." if 1 <= n <= 10 else ""),
            {"n": n} if 1 <= n <= 10 else None,
        )
    if re.search(r"\bis\b.*\bcube\b|\bperfect cube\b", t) and ns:
        N = ns[0]
        r = _is_cube(N)
        return (
            (
                f"Yes! **{m(N)} = {m(r)}³** ({m(r)} × {m(r)} × {m(r)})."
                if r is not None
                else f"No, {m(N)} is not a perfect cube: it sits between {int(abs(N) ** (1 / 3))}³ and {int(abs(N) ** (1 / 3)) + 1}³."
            ),
            {"n": abs(r)} if r is not None and 1 <= abs(r) <= 10 else None,
        )
    if (re.search(r"cubed|\^ ?3|³|cube of", t)) and ns:
        n = ns[0]
        return (
            f"{m(n)}³ = {m(n)} × {m(n)} × {m(n)} = **{m(n**3)}**."
            + (" Look: the picture builds it." if 1 <= n <= 10 else ""),
            {"n": n} if 1 <= n <= 10 else None,
        )
    if re.search(r"pattern|last digit|end", t):
        row = ", ".join(f"{d}→{CUBE_LAST[d]}" for d in range(10))
        return (
            "Yes, there's a neat one! The **last digit of a cube** depends only on the last digit of the number: "
            f"{row}. Every digit 0–9 appears, so (unlike squares) a cube can end in **any** digit, and 2↔8, 3↔7 swap.",
            None,
        )
    if re.search(r"grow|fast|big|quick", t):
        return (
            "Because a cube grows in **three** directions at once. Side 2 → 8 blocks, side 3 → 27, side 4 → 64, side 5 → 125. "
            "Double the side and you need **8 times** the blocks (2 × 2 × 2). A square only grows in two directions: 4 times.",
            None,
        )
    if re.search(r"square.*cube|cube.*square|difference", t):
        n = int(p.get("n", 3))
        return (
            f"A **square** is flat: {n} × {n} = {n * n} tiles. A **cube** has depth too: {n} × {n} × {n} = {n**3} blocks. "
            "Squares measure area, cubes measure volume.",
            None,
        )
    if re.search(r"what is a cube|what are cubes|cube number|meaning", t):
        return (
            "A **cube number** is a number times itself, times itself again: n³ = n × n × n. 1, 8, 27, 64, 125… "
            "It's how many small blocks make a big cube.",
            None,
        )
    return None


def cube_try_value(rng: random.Random) -> dict[str, Any] | None:
    n = rng.randint(2, 9)
    return _item(
        "number",
        "cubes",
        f"What is **{n}³**?",
        n**3,
        f"{n} × {n} × {n} = {n * n} × {n} = **{n**3}**.",
    )


def cube_try_root(rng: random.Random) -> dict[str, Any] | None:
    n = rng.randint(2, 10)
    return _item(
        "number",
        "cubes",
        f"What is **∛{n**3}**?",
        n,
        f"{n} × {n} × {n} = {n**3}, so ∛{n**3} = **{n}**.",
    )


def cube_try_last(rng: random.Random) -> dict[str, Any] | None:
    n = rng.choice([x for x in range(12, 99) if x % 10 not in (0, 1, 5, 6)])
    d = n % 10
    return _item(
        "number",
        "cubes",
        f"What is the **last digit** of {n}³?",
        n**3 % 10,
        f"Only the last digit matters: {d}³ = {d**3}, which ends in **{d**3 % 10}** ({n}³ = {n**3}).",
    )


def cube_try_odd(rng: random.Random) -> dict[str, Any] | None:
    cubes = [k**3 for k in rng.sample(range(2, 10), 3)]
    while True:
        x = rng.randint(10, 800)
        if _is_cube(x) is None:
            break
    opts = [m(c) for c in cubes] + [m(x)]
    rng.shuffle(opts)
    return _item(
        "odd",
        "cubes",
        "Which one is **not** a perfect cube?",
        m(x),
        f"{', '.join(f'{c} = {_is_cube(c)}³' for c in cubes)}. **{x}** isn't a cube.",
        options=opts,
    )


# ================================================================ powers and exponents
def pow_facts(p: dict[str, Any]) -> list[str]:
    b, e = int(p.get("base", 2)), int(p.get("exp", 5))
    chain = " × ".join([str(b)] * e) if e <= 8 else f"{b} × {b} × … ({e} times)"
    return [
        f"{b}^{e} = {chain} = **{b**e:,}**".replace(",", "\u202f"),
        f"Each step multiplies by {b}",
        f"{b}^{e + 1} would be {b ** (e + 1):,}".replace(",", "\u202f"),
    ]


def pow_answer(text: str, p: dict[str, Any]) -> tuple[str, dict[str, Any] | None] | None:
    t = (text or "").lower()
    POW = r"([-−]?\d+)\s*(?:\^|\*\*|to the power(?: of)?|raised to(?: the power of)?)\s*([-−]?\d+)"
    two = re.findall(POW, t)
    if len(two) >= 2 and re.search(r"bigger|greater|larger|smaller|compare|\bvs\b|\bor\b", t):
        (b1, e1), (b2, e2) = [
            (int(b.replace("−", "-")), int(e.replace("−", "-"))) for b, e in two[:2]
        ]
        if all(0 <= e <= 40 and abs(b) <= 1000 for b, e in ((b1, e1), (b2, e2))):
            v1, v2 = b1**e1, b2**e2
            big = f"{m(b1)}^{e1}" if v1 > v2 else f"{m(b2)}^{e2}"
            return (
                (
                    f"{m(b1)}^{e1} = **{m(v1)}** and {m(b2)}^{e2} = **{m(v2)}**, so "
                    + ("they're equal!" if v1 == v2 else f"**{big}** is bigger.")
                    + (
                        " Swapping base and exponent changes the answer a lot: the exponent matters more."
                        if (b1, e1) == (e2, b2) and v1 != v2
                        else ""
                    )
                ),
                {"base": b1, "exp": e1} if 2 <= b1 <= 10 and 1 <= e1 <= 10 else None,
            )
    mm = re.search(POW, t)
    if mm and not re.search(r"\bwhy\b", t):
        b, e = int(mm.group(1).replace("−", "-")), int(mm.group(2).replace("−", "-"))
        if e < 0:
            return (
                f"A negative power means 'one over': {m(b)}^{m(e)} = 1 / {m(b)}^{-e} = 1/{b**-e}.",
                None,
            )
        if e > 40 or abs(b) > 1000:
            return ("That's a giant number! Try a smaller one, like 2^10 = 1024.", None)
        v = b**e
        return (
            f"{m(b)}^{e} = {' × '.join([('(' + m(b) + ')') if b < 0 else m(b)] * e) if e <= 6 else f'{m(b)} multiplied {e} times'} = **{m(v)}**."
            + (
                " A negative number to an even power is positive; to an odd power, negative."
                if b < 0
                else ""
            ),
            {"base": b, "exp": e} if 2 <= b <= 10 and 1 <= e <= 10 else None,
        )
    if re.search(r"power(?: of)? (0|zero)\b|\^ ?0\b|⁰", t):
        return (
            "Any number (except 0) to the power 0 is **1**. Look at the pattern: 2³ = 8, 2² = 4, 2¹ = 2, 2⁰ = 1: each step divides by 2.",
            None,
        )
    if re.search(
        r"what is (a|an) (power|exponent)|meaning|what are (powers|exponents|indices)|index", t
    ):
        return (
            "A **power** is repeated multiplication. In 2⁵, 2 is the **base** and 5 is the **exponent** (or index): "
            "2⁵ = 2 × 2 × 2 × 2 × 2 = 32. Squares are powers of 2: n² = n × n.",
            None,
        )
    if re.search(r"bigger|greater|compare|vs", t):
        return (
            "Compare by working them out: 2¹⁰ = 1024 but 10² = 100. Powers grow FAST: doubling 10 times passes a thousand.",
            None,
        )
    return None


def pow_try_two(rng: random.Random) -> dict[str, Any] | None:
    k = rng.randint(3, 10)
    return _item(
        "number",
        "powers",
        f"What is **2^{k}**?",
        2**k,
        f"Double {k} times: {' × '.join(['2'] * k)} = **{2**k}**.",
    )


def pow_try_ten(rng: random.Random) -> dict[str, Any] | None:
    k = rng.randint(2, 7)
    return _item(
        "number",
        "powers",
        f"How many **zeros** does 10^{k} have?",
        k,
        f"10^{k} = {10**k:,}".replace(",", "\u202f") + f": **{k}** zeros, one for each 10.",
    )


def pow_try_compare(rng: random.Random) -> dict[str, Any] | None:
    a, b = rng.choice([(2, 10), (3, 4), (2, 6), (5, 3)])
    lhs, r = f"{a}^{b}", f"{b}^{a}"
    lv, rv = a**b, b**a
    right = lhs if lv > rv else r if rv > lv else "They are equal"
    return _item(
        "choice",
        "powers",
        f"Which is bigger: **{lhs}** or **{r}**?",
        right,
        f"{lhs} = {lv} and {r} = {rv}"
        + (", so they're equal." if lv == rv else f", so **{right}** is bigger."),
        options=[lhs, r, "They are equal"],
    )


# ================================================================ Pythagorean triplets
BASE_TRIPLETS = [(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29), (9, 40, 41)]


def tri_from(p: dict[str, Any]) -> tuple[int, int, int]:
    mm, n, k = int(p.get("m", 2)), int(p.get("n", 1)), int(p.get("k", 1))
    mm, n = max(mm, n + 1), max(1, n)
    a, b = sorted((mm * mm - n * n, 2 * mm * n))
    return k * a, k * b, k * (mm * mm + n * n)


def tri_params(a: int, b: int, c: int) -> dict[str, int] | None:
    """The slider values (m, n, scale) that draw this triplet, if the sliders can reach it (m 2–6, scale 1–3)."""
    want = tuple(sorted((a, b, c)))
    for mm in range(2, 7):
        for n in range(1, mm):
            for k in range(1, 4):
                if tri_from({"m": mm, "n": n, "k": k}) == want:
                    return {"m": mm, "n": n, "k": k}
    return None


def tri_facts(p: dict[str, Any]) -> list[str]:
    a, b, c = tri_from(p)
    return [
        f"Sides **{a}, {b}, {c}**",
        f"{a}² + {b}² = {a * a} + {b * b} = **{a * a + b * b}**",
        f"{c}² = **{c * c}**: they match, so it's a right angle",
    ]


def tri_answer(text: str, p: dict[str, Any]) -> tuple[str, dict[str, Any] | None] | None:
    t = (text or "").lower()
    ns = [int(x) for x in nums(t) if isinstance(x, int) and x > 0]
    if len(ns) >= 3 and re.search(r"triplet|triple|right|pythag|is", t):
        a, b, c = sorted(ns[:3])
        ok = a * a + b * b == c * c
        return (
            (
                f"Yes! **{a}² + {b}² = {a * a} + {b * b} = {c * c} = {c}²**, so ({a}, {b}, {c}) is a Pythagorean triplet."
                if ok
                else f"No: {a}² + {b}² = {a * a + b * b}, but {c}² = {c * c}. They'd need to be equal."
            ),
            tri_params(a, b, c) if ok else None,
        )
    if len(ns) >= 2 and re.search(r"hypotenuse|longest|third side|missing", t):
        a, b = ns[:2]
        c2 = a * a + b * b
        c = math.isqrt(c2)
        if c * c == c2:
            return (
                f"The hypotenuse is √({a}² + {b}²) = √{c2} = **{c}**. So ({min(a, b)}, {max(a, b)}, {c}) is a triplet!"
                + (" Look: the picture shows it." if tri_params(a, b, c) else ""),
                tri_params(a, b, c),
            )
        return (
            f"The hypotenuse is √({a}² + {b}²) = √{c2} ≈ **{math.sqrt(c2):.2f}**: not a whole number, so this isn't a triplet.",
            None,
        )
    if re.search(r"make|find|another|how.*(get|find)|formula|more triplets", t):
        return (
            "Here's a recipe that always works: pick two whole numbers m > n. Then **m² − n², 2mn, m² + n²** is a triplet. "
            "m = 2, n = 1 gives 3, 4, 5; m = 3, n = 2 gives 5, 12, 13. Move the sliders to try!",
            None,
        )
    if re.search(r"what is|meaning|pythagoras|theorem", t):
        return (
            "In a right-angled triangle, the square on the longest side equals the two other squares added: **a² + b² = c²**. "
            "When all three sides are whole numbers, like 3, 4, 5, they make a **Pythagorean triplet**.",
            None,
        )
    return None


def tri_try_hyp(rng: random.Random) -> dict[str, Any] | None:
    a, b, c = rng.choice(BASE_TRIPLETS[:4])
    k = rng.randint(1, 3)
    return _item(
        "number",
        "triplets",
        f"A right triangle has short sides **{k * a}** and **{k * b}**. How long is the longest side?",
        k * c,
        f"{k * a}² + {k * b}² = {(k * a) ** 2} + {(k * b) ** 2} = {(k * c) ** 2} = {k * c}², so the longest side is **{k * c}**.",
    )


def tri_try_tf(rng: random.Random) -> dict[str, Any] | None:
    a, b, c = rng.choice(BASE_TRIPLETS)
    real = rng.random() < 0.5
    if not real:
        c += rng.choice([1, 2])
    ok = a * a + b * b == c * c
    return _item(
        "tf",
        "triplets",
        f"**({a}, {b}, {c}) is a Pythagorean triplet.**",
        "True" if ok else "False",
        f"{a}² + {b}² = {a * a + b * b} and {c}² = {c * c}: "
        + ("equal, so it's a triplet." if ok else "not equal, so it isn't."),
        options=["True", "False"],
        ask="True or false?",
    )


def tri_try_leg(rng: random.Random) -> dict[str, Any] | None:
    a, b, c = rng.choice(BASE_TRIPLETS[:4])
    return _item(
        "number",
        "triplets",
        f"A right triangle has longest side **{c}** and one short side **{a}**. How long is the other short side?",
        b,
        f"{c}² − {a}² = {c * c} − {a * a} = {b * b} = {b}², so the other side is **{b}**.",
    )


# ================================================================ square roots that aren't whole numbers
def root_facts(p: dict[str, Any]) -> list[str]:
    N = int(p.get("N", 2))
    lo = math.isqrt(N)
    if lo * lo == N:
        return [f"√{N} = **{lo}** exactly ({lo} × {lo} = {N})"]
    v = math.sqrt(N)
    t = int(v * 10) / 10
    return [
        f"{lo}² = {lo * lo} < {N} < {(lo + 1) ** 2} = {lo + 1}², so √{N} is between **{lo} and {lo + 1}**",
        f"Zoom in: {t:.1f}² = {t * t:.2f} and {t + 0.1:.1f}² = {(t + 0.1) ** 2:.2f}, so √{N} is between **{t:.1f} and {t + 0.1:.1f}**",
        f"√{N} ≈ **{v:.3f}**… the digits never end or repeat",
    ]


def root_detect(text: str) -> bool:
    t = (text or "").lower()
    if re.search(r"irrational|never ends|decimal.*(root|√)|(root|√).*decimal", t):
        return True
    mm = re.search(r"(?:square root of|√)\s*(\d+)", t)
    return mm is not None and math.isqrt(int(mm.group(1))) ** 2 != int(mm.group(1))


def root_answer(text: str, p: dict[str, Any]) -> tuple[str, dict[str, Any] | None] | None:
    t = (text or "").lower()
    mm = re.search(r"(?:square root of|√|root of|root)\s*(\d+)", t)
    if re.search(r"irrational|never end|never stop|go on forever|repeat", t):
        N = int(mm.group(1)) if mm else 2
        if math.isqrt(N) ** 2 != N:
            return (
                f"√{N} = {math.sqrt(N):.8f}… goes on forever without repeating. Here's why it can't stop: if √{N} were a "
                f"fraction a/b, then a² = {N} × b², and that never works out for a number that isn't a perfect square. "
                "A number like that is **irrational**. The number line can zoom in for ever and still find new digits.",
                None,
            )
    if mm:
        N = int(mm.group(1))
        lo = math.isqrt(N)
        if lo * lo == N:
            return (
                f"√{N} = **{lo}** exactly, because {lo} × {lo} = {N}.",
                {"N": N} if N <= 400 else None,
            )
        return (
            f"√{N} isn't a whole number. {lo}² = {lo * lo} and {lo + 1}² = {(lo + 1) ** 2}, so it's between {lo} and {lo + 1}: "
            f"about **{math.sqrt(N):.3f}**. Watch the number line zoom in.",
            {"N": N} if N <= 400 else None,
        )
    if re.search(r"irrational|never end|repeat", t):
        return (
            "√2 = 1.41421356… goes on forever without repeating: a number like that is **irrational**. "
            "Every square root of a whole number that isn't a perfect square is irrational.",
            None,
        )
    return None


def root_try_place(rng: random.Random) -> dict[str, Any] | None:
    return formats.make_place("sq_estimate", rng)


def root_try_between(rng: random.Random) -> dict[str, Any] | None:
    while True:
        N = rng.randint(10, 200)
        if math.isqrt(N) ** 2 != N:
            break
    lo = math.isqrt(N)
    return _item(
        "number",
        "roots",
        f"√{N} lies between two whole numbers. What is the **smaller** one?",
        lo,
        f"{lo}² = {lo * lo} and {lo + 1}² = {(lo + 1) ** 2}, so √{N} is between {lo} and {lo + 1}: the smaller is **{lo}**.",
    )


def root_try_tenth(rng: random.Random) -> dict[str, Any] | None:
    N = rng.choice([2, 3, 5, 6, 7, 8, 10, 11, 12, 13])
    v = math.sqrt(N)
    t = int(v * 10) / 10
    opts = [f"{t:.1f}", f"{t + 0.1:.1f}", f"{t - 0.1:.1f}"]
    rng.shuffle(opts)
    return _item(
        "choice",
        "roots",
        f"√{N} is between which tenth and the next? Pick the **lower** one.",
        f"{t:.1f}",
        f"{t:.1f}² = {t * t:.2f} and {t + 0.1:.1f}² = {(t + 0.1) ** 2:.2f}. {N} is between, so √{N} is just above **{t:.1f}**.",
        options=opts,
    )


# ================================================================ negative × negative (Class 7 stretch)
def nn_facts(p: dict[str, Any]) -> list[str]:
    b = int(p.get("b", -2))
    rows = [f"{a} × ({m(b)}) = {m(a * b)}" for a in (3, 2, 1, 0, -1, -2)]
    return [
        "Watch the pattern, going down one row at a time:",
        *rows,
        f"Each step adds {m(-b)}: so a negative times a negative is **positive**",
    ]


def nn_detect(text: str) -> bool:
    t = (text or "").lower()
    return bool(
        re.search(
            r"(negative|minus)\s*(times|×|x|multiplied by|into)\s*(a\s*)?(negative|minus)|"
            r"\([-−]\d+\)\s*[×x*]\s*\([-−]\d+\)|two negatives",
            t,
        )
    )


def nn_answer(text: str, p: dict[str, Any]) -> tuple[str, dict[str, Any] | None] | None:
    t = (text or "").lower()
    ns = [int(x) for x in nums(t) if isinstance(x, int)]
    if re.search(r"three negatives|3 negatives|odd number of negatives|many negatives", t):
        return (
            "Pair them up! (−2) × (−3) = 6 (positive), then 6 × (−4) = **−24**. Each PAIR of negatives makes a positive, "
            "so an **even** number of negatives gives a positive answer and an **odd** number (like three) gives a negative one.",
            None,
        )
    why = bool(re.search(r"\bwhy\b|\bhow come\b", t))
    if len(ns) >= 2 and re.search(r"[×x*]|times|multipl", t):
        a, b = ns[:2]
        out = f"({m(a)}) × ({m(b)}) = **{m(a * b)}**. " + (
            "Two negatives make a positive."
            if a < 0 and b < 0
            else "One negative makes it negative."
            if (a < 0) != (b < 0)
            else ""
        )
        if why and a < 0 and b < 0:
            out += (
                f" Why? Look down the table: 1 × ({m(b)}) = {m(b)}, 0 × ({m(b)}) = 0, and each row goes UP by {m(-b)}. "
                f"Keep going and (−1) × ({m(b)}) = {m(-b)}: the pattern forces the answer to be positive."
            )
        return (out, {"b": b} if -9 <= b <= -1 else None)
    if re.search(r"why|how|negative|minus", t):
        return (
            "Look at the pattern in the table: 3 × (−2) = −6, 2 × (−2) = −4, 1 × (−2) = −2, 0 × (−2) = 0. Each row goes UP by 2. "
            "Keep going: (−1) × (−2) = **2**, (−2) × (−2) = **4**. So a negative times a negative is positive: the pattern forces it.",
            None,
        )
    return None


def nn_try_value(rng: random.Random) -> dict[str, Any] | None:
    a, b = rng.randint(2, 9), rng.randint(2, 9)
    return _item(
        "number",
        "negneg",
        f"Work out **({MINUS}{a}) × ({MINUS}{b})**.",
        a * b,
        f"Two negatives make a positive: {a} × {b} = **{a * b}**.",
    )


def nn_try_odd(rng: random.Random) -> dict[str, Any] | None:
    return formats.make_odd("int_mul", rng)


def nn_try_next(rng: random.Random) -> dict[str, Any] | None:
    b = -rng.randint(2, 6)
    return _item(
        "number",
        "negneg",
        f"Continue the pattern: 1 × ({m(b)}) = {m(b)}, 0 × ({m(b)}) = 0, ({MINUS}1) × ({m(b)}) = ?",
        -b,
        f"Each step adds {-b}: {m(b)}, 0, **{-b}**.",
    )


# ================================================================ distance between two points (Class 9 stretch)
def dist_facts(p: dict[str, Any]) -> list[str]:
    x1, y1, x2, y2 = (int(p.get(k, d)) for k, d in (("x1", -1), ("y1", -1), ("x2", 2), ("y2", 3)))
    dx, dy = abs(x2 - x1), abs(y2 - y1)
    d2 = dx * dx + dy * dy
    d = math.isqrt(d2)
    return [
        f"Across: {dx}, up: {dy}",
        f"Distance² = {dx}² + {dy}² = {d2}",
        f"Distance = √{d2} = **{d}**"
        if d * d == d2
        else f"Distance = √{d2} ≈ **{math.sqrt(d2):.2f}**",
    ]


PT = re.compile(r"\(\s*([-−]?\d+)\s*,\s*([-−]?\d+)\s*\)")


def _short(x: float) -> str:
    return str(int(round(x))) if abs(x - round(x)) < 1e-9 else f"{x:.2f}"


def dist_answer(text: str, p: dict[str, Any]) -> tuple[str, dict[str, Any] | None] | None:
    pts = [(int(a.replace("−", "-")), int(b.replace("−", "-"))) for a, b in PT.findall(text or "")]
    if len(pts) >= 2:
        (x1, y1), (x2, y2) = pts[:2]
        dx, dy = abs(x2 - x1), abs(y2 - y1)
        d2 = dx * dx + dy * dy
        d = math.isqrt(d2)
        res = f"**{d}**" if d * d == d2 else f"√{d2} ≈ **{math.sqrt(d2):.2f}**"
        return (
            f"Across {dx}, up {dy}: the distance is √({dx}² + {dy}²) = √{d2} = {res}. It's Pythagoras on the grid!",
            {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
            if max(map(abs, (x1, y1, x2, y2))) <= 8
            else None,
        )
    t = (text or "").lower()
    if re.search(r"shorter|longer|diagonal|straight line|shortcut", t):
        x1, y1, x2, y2 = (int(p.get(k, 0)) for k in ("x1", "y1", "x2", "y2"))
        dx, dy = abs(x2 - x1) or 3, abs(y2 - y1) or 4
        return (
            f"Yes, always! Across {dx} and up {dy} is {dx + dy} steps, but the straight line is √({dx}² + {dy}²) "
            f"{'=' if math.hypot(dx, dy).is_integer() else '≈'} **{_short(math.hypot(dx, dy))}**. The long side of a triangle is always shorter than the other two added together.",
            None,
        )
    if re.search(r"formula|how|what", t):
        return (
            "Draw a right triangle: go across (the x gap) and up (the y gap). The distance is the long side: "
            "**√((x₂ − x₁)² + (y₂ − y₁)²)**. From (0, 0) to (3, 4): √(9 + 16) = 5.",
            None,
        )
    return None


def dist_try(rng: random.Random) -> dict[str, Any] | None:
    a, b, c = rng.choice([(3, 4, 5), (6, 8, 10), (5, 12, 13)])
    x1, y1 = rng.randint(-4, 1), rng.randint(-4, 1)
    sx, sy = rng.choice([(1, 1), (1, 1), (1, -1)])
    x2, y2 = x1 + a, y1 + sy * b
    if max(map(abs, (x2, y2))) > 12:
        x1, y1, x2, y2 = 0, 0, a, b
    return _item(
        "number",
        "distance",
        f"How far is it from **({m(x1)}, {m(y1)})** to **({m(x2)}, {m(y2)})**?",
        c,
        f"Across {a}, up {b}: √({a}² + {b}²) = √{a * a + b * b} = **{c}**.",
    )


def dist_try_choice(rng: random.Random) -> dict[str, Any] | None:
    return _item(
        "choice",
        "distance",
        "From (0, 0) to (1, 1): how far is it?",
        "√2 (about 1.41)",
        "Across 1, up 1: √(1² + 1²) = √2 ≈ 1.41. Not 2: the diagonal is shorter than going across and up.",
        options=["2", "√2 (about 1.41)", "1"],
    )


def dist_detect(text: str) -> bool:
    t = (text or "").lower()
    return bool(
        re.search(
            r"distance (between|from).*\(.*\).*\(|distance formula|diagonal distance|how far.*\(.*\).*\(",
            t,
        )
    ) and not re.search(r"along (the )?(x|y)", t)


# ================================================================ the registry
IDEAS: dict[str, Idea] = {
    i.id: i
    for i in [
        Idea(
            "cubes",
            "Cubes and cube roots",
            [8, 9],
            "A cube number is n × n × n: how many small blocks build a big cube. Squares are flat; cubes have depth.",
            "cubes",
            {"n": 3},
            _rx(r"\bcubes?\b|\bcubed\b|cube roots?|∛|\d\s*\^\s*3\b|\d³|\b1729\b|ramanujan"),
            cube_facts,
            cube_answer,
            [cube_try_value, cube_try_root, cube_try_last, cube_try_odd],
            [
                "Is there a pattern in the last digits?",
                "What is 7 cubed?",
                "Is 512 a perfect cube?",
                "What's special about 1729?",
            ],
            [
                "is there any pattern in cube?",
                "what is 5 cubed",
                "cube root of 343",
                "what's a cube number?",
            ],
            "Cube numbers n³ = n × n × n and cube roots (NCERT Class 8, 'A Square and a Cube'). Picture: a cube built from unit blocks.",
            ["sq_area", "sq_root"],
        ),
        Idea(
            "powers",
            "Powers and exponents",
            [7, 8, 9],
            "A power is repeated multiplication: 2⁵ = 2 × 2 × 2 × 2 × 2. Powers grow very fast.",
            "powers",
            {"base": 2, "exp": 5},
            _rx(
                r"\bpowers? of\b|\bexponents?\b|to the power|raised to|\b\d+\s*\^\s*\d+|\bindices\b"
            ),
            pow_facts,
            pow_answer,
            [pow_try_two, pow_try_ten, pow_try_compare],
            [
                "What is 2 to the power 10?",
                "Why is anything to the power 0 equal to 1?",
                "Which is bigger, 2^10 or 10^2?",
            ],
            ["what is 2 to the power 8", "what are exponents?", "3^4"],
            "Powers and exponents: base^exponent as repeated multiplication. Picture: a row of bars growing by the base each step.",
            ["sq_area"],
        ),
        Idea(
            "triplets",
            "Pythagorean triplets",
            [8, 9],
            "In a right-angled triangle a² + b² = c². Whole-number sides like 3, 4, 5 are Pythagorean triplets.",
            "triplets",
            {"m": 2, "n": 1, "k": 1},
            _rx(r"pythag|triplets?|\btriples?\b|hypotenuse|right[- ]angled triangle"),
            tri_facts,
            tri_answer,
            [tri_try_hyp, tri_try_tf, tri_try_leg],
            [
                "Is 5, 12, 13 a triplet?",
                "How do I make more triplets?",
                "What's the hypotenuse if the sides are 6 and 8?",
            ],
            [
                "what is a pythagorean triplet",
                "is 6 8 10 a triplet",
                "find the hypotenuse of 9 and 12",
            ],
            "Pythagorean triplets (a, b, c) with a² + b² = c²; generator m² − n², 2mn, m² + n². Picture: a right triangle with squares on its sides.",
            ["sq_area", "sq_root", "co_mid"],
        ),
        Idea(
            "roots",
            "Square roots that aren't whole",
            [8],
            "√50 isn't a whole number: it's between 7 and 8, about 7.07. Zoom in on the number line to see its digits.",
            "roots",
            {"N": 2},
            root_detect,
            root_facts,
            root_answer,
            [root_try_place, root_try_between, root_try_tenth],
            [
                "What is the square root of 2?",
                "Why does √2 never end?",
                "What is the square root of 50?",
            ],
            [
                "what is the square root of 50",
                "is root 2 irrational",
                "square root of 7 in decimals",
            ],
            "Square roots of non-square numbers: squeezing between squares, then tenths and hundredths. Picture: a number line that zooms in.",
            ["sq_root", "sq_estimate"],
        ),
        Idea(
            "negneg",
            "Why negative × negative is positive",
            [7],
            "(−3) × (−2) = 6. A pattern of multiplications shows why two negatives make a positive.",
            "negneg",
            {"b": -2},
            nn_detect,
            nn_facts,
            nn_answer,
            [nn_try_value, nn_try_odd, nn_try_next],
            ["Why is (−3) × (−2) positive?", "What is (−4) × (−5)?", "What about three negatives?"],
            ["why is negative times negative positive", "what is (-3) x (-4)", "minus times minus"],
            "Multiplying two negative integers (NCERT Class 7 Integers). Picture: a multiplication table pattern on a number line.",
            ["int_mul"],
        ),
        Idea(
            "distance",
            "Distance between two points",
            [9],
            "From (0, 0) to (3, 4) is 5: go across, go up, and the straight line is the long side of a right triangle.",
            "distance",
            {"x1": -1, "y1": -1, "x2": 2, "y2": 3},
            dist_detect,
            dist_facts,
            dist_answer,
            [dist_try, dist_try_choice],
            [
                "How far is it from (1, 2) to (4, 6)?",
                "What is the distance formula?",
                "Is the diagonal shorter than across and up?",
            ],
            [
                "distance between (1,2) and (4,6)",
                "what is the distance formula",
                "how far is (0,0) from (3,4)",
            ],
            "Distance between two points on the coordinate plane by Pythagoras. Picture: a grid with the right triangle drawn.",
            ["co_mid", "co_dist"],
        ),
    ]
}
for _i in IDEAS.values():
    IDEA_TAG[_i.id] = _i.title

VISUALS = {
    "cubes",
    "powers",
    "triplets",
    "roots",
    "negneg",
    "distance",
}  # what frontend/src/explore/Explorers.tsx can draw


def detect(text: str, grade: int | None = None) -> Idea | None:
    """The idea a question is about, if any (an idea for the child's own class first)."""
    hits = [i for i in IDEAS.values() if i.detect(text)]
    if not hits:
        return None
    if grade is not None:
        mine = [i for i in hits if grade in i.grades]
        return (mine or hits)[0]
    return hits[0]


def card(idea: Idea) -> dict[str, Any]:
    return {
        "id": idea.id,
        "title": idea.title,
        "blurb": idea.blurb,
        "visual": idea.visual,
        "defaults": dict(idea.defaults),
        "suggest": list(idea.suggest),
        "grades": list(idea.grades),
        "facts": idea.facts(idea.defaults),
    }


def ideas_for(grade: int) -> list[dict[str, Any]]:
    mine = [card(i) for i in IDEAS.values() if grade in i.grades]
    rest = [card(i) for i in IDEAS.values() if grade not in i.grades]
    return mine + rest


def clean_params(idea: Idea, params: dict[str, Any] | None) -> dict[str, Any]:
    """Only the idea's own numbers, as whole numbers in a safe range (the screen sends them back)."""
    out = dict(idea.defaults)
    for k, v in (params or {}).items():
        if k in out:
            try:
                out[k] = max(-50, min(400, int(v)))
            except (TypeError, ValueError):
                pass
    return out


def try_item(idea: Idea, rng: random.Random) -> dict[str, Any] | None:
    makers = idea.tries[:]
    rng.shuffle(makers)
    for mk in makers:
        try:
            it = mk(rng)
        except Exception:  # noqa: BLE001
            it = None
        if it:
            it["idea"] = idea.id
            it["tag"] = idea.title
            return it
    return None


def audit_idea(idea: Idea) -> list[str]:
    probs: list[str] = []
    if idea.visual not in VISUALS:
        probs.append(f"no picture '{idea.visual}' in the frontend list (explore.VISUALS)")
    if len(idea.suggest) < 3:
        probs.append("needs at least 3 suggested questions")
    for ex in idea.examples:
        if not idea.detect(ex):
            probs.append(f"doesn't recognise its own example '{ex}'")
    for q in [
        *idea.suggest,
        *idea.examples,
    ]:  # a suggested chip must always get a worked-out answer, offline too
        if not idea.answer(q, idea.defaults):
            probs.append(f"the engine can't answer '{q}'")
    rng = random.Random(7)
    good = 0
    for _ in range(12):
        it = try_item(idea, rng)
        if it and formats.mark(it, it["_answer"]).get("ok"):
            good += 1
    if good < 12:
        probs.append(f"try-it questions failed {12 - good} of 12 times")
    try:
        if not idea.facts(idea.defaults):
            probs.append("facts() is empty")
    except Exception as e:  # noqa: BLE001
        probs.append(f"facts() breaks: {e}")
    return probs
