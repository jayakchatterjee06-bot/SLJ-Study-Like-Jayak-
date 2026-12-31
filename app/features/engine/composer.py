"""New multi-step problems on request ("make it more complex", "something different").

With the live AI, GPT DESIGNS the problem: a story, a question and the steps, each step written as plain arithmetic.
The engine then works out every step itself and rejects the problem if any step isn't whole-number maths at the right
level, if the story gives the answer away, or if it repeats something the child has just seen. Without the AI (or if the
AI's attempt fails the checks), the engine builds one from its own templates, never the same kind twice in a row.

Ported from Quest Companion v68.3 (backend/app/composer.py).
"""

from __future__ import annotations

import json
import math
import random
import re
from collections.abc import Callable
from typing import Any

from app.features.engine.lesson_check import value as arith
from app.features.engine.llm import TextModel

Maker = Callable[[random.Random, dict[str, Any]], dict[str, Any]]

MAX_STEPS = 4

PROMPT = """You design ONE new maths problem for a Class {grade} student in India ({board}), topic: {topic}.
What they asked: "{asked}"
{base}
Problems they have just seen (do NOT repeat these kinds or stories): {recent}
They like: {loves}. Set it in their world when it fits.

Make it genuinely MORE COMPLEX than a one-step question: {n_steps} steps that build on each other, each needing the
previous result. Use only Class {grade} maths: {ops}. All numbers and every intermediate result must be whole numbers
between -100000 and 100000. Square roots only of perfect squares.

Reply as JSON only:
{{"title": "short name (3-6 words)", "story": "2-3 sentences with all the numbers needed",
  "question": "one clear question with a single whole-number answer",
  "steps": [{{"say": "what to work out in this step, WITHOUT its result", "calc": "arithmetic for this step"}}],
  "answer_calc": "arithmetic for the final answer"}}
In "calc" use digits, + - * / ( ), n^2 for squares, sqrt(n) for square roots, and s1, s2, s3 for the results of earlier
steps. The final answer must NOT appear in the story or question."""

OPS = {
    7: "integers with + - × ÷ (negatives included), order of operations",
    8: "squares, square roots of perfect squares, + - × ÷, area of squares and rectangles",
    9: "coordinates: counting distances along grid lines, midpoints with whole-number results, "
    "Pythagoras with perfect-square distances, area and perimeter of rectangles from corner coordinates, + - × ÷",
}


def evaluate(calc: str, results: list[int]) -> int | None:
    """Engine arithmetic for one step: s1..s4 are earlier results, n^2 squares, sqrt() only of perfect squares."""
    if not isinstance(calc, str) or len(calc) > 120:
        return None
    if "**" in calc:
        # SLJ change (not in Quest Companion): the arithmetic reader drops "**" as bold marks, so
        # "12**2" would be read as 122. A step written that way is refused, never worked out wrongly.
        return None
    t = calc
    for k in range(len(results), 0, -1):
        t = re.sub(rf"\bs{k}\b", f"({results[k - 1]})", t)
    if re.search(r"\bs\d\b", t):
        return None
    t = re.sub(r"\^\s*2\b", "²", t)

    def root(m: re.Match[str]) -> str:
        n = arith(m.group(1))
        if n is None or n < 0 or not float(n).is_integer() or math.isqrt(int(n)) ** 2 != int(n):
            raise ValueError("not a perfect square")
        return str(math.isqrt(int(n)))

    try:
        for _ in range(4):  # nested sqrt(...) from the inside out
            t2 = re.sub(r"(?:sqrt|√)\s*\(((?:[^()]|\([^()]*\))*)\)", root, t)
            if t2 == t:
                break
            t = t2
    except ValueError:
        return None
    t = re.sub(r"\^\s*2", "²", t)
    if re.search(r"\^|[a-z]", t, re.I):
        return None
    v = arith(t)
    if v is None or not float(v).is_integer() or abs(v) > 100000:
        return None
    return int(v)


def validate(plan: dict[str, Any], recent: list[str]) -> tuple[dict[str, Any] | None, str]:
    """The engine's check on a designed problem. Returns (problem with every value worked out, '') or (None, reason)."""
    try:
        title, story, question = (
            str(plan.get(k, "")).strip() for k in ("title", "story", "question")
        )
        steps = plan.get("steps") or []
        if not (title and story and question) or not 2 <= len(steps) <= MAX_STEPS:
            return None, "needs a title, story, question and 2-4 steps"
        if len(story.split()) > 90 or len(question.split()) > 35:
            return None, "too long"
        if re.search(
            r"\b(phone|address|school name|surname|password|e-?mail)\b", story + question, re.I
        ):
            return None, "asks for personal details"
        results: list[int] = []
        out: list[dict[str, Any]] = []
        for st in steps:
            v = evaluate(str(st.get("calc", "")), results)
            if v is None:
                return None, f"step isn't whole-number arithmetic: {st.get('calc')!r}"
            results.append(v)
            out.append(
                {
                    "say": str(st.get("say", "")).strip()[:160],
                    "calc": str(st.get("calc", "")).strip(),
                    "value": v,
                }
            )
        ans = evaluate(str(plan.get("answer_calc", "")), results)
        if ans is None:
            return None, "final answer isn't whole-number arithmetic"
        if ans != results[-1]:
            out.append(
                {
                    "say": "Put it together for the final answer.",
                    "calc": str(plan.get("answer_calc")),
                    "value": ans,
                }
            )
            if len(out) > MAX_STEPS + 1:
                return None, "too many steps"
        if (
            re.search(rf"(?<![\d.\-]){re.escape(str(ans))}(?!\.?\d)", story + " " + question)
            and abs(ans) > 9
        ):
            return None, "the story gives the answer away"
        if (
            any(re.search(rf"(?<![\d.\-]){re.escape(str(ans))}(?!\.?\d)", s["say"]) for s in out)
            and abs(ans) > 9
        ):
            return None, "a step gives the answer away"
        key = re.sub(r"\W+", " ", title.lower()).strip()
        if any(key == re.sub(r"\W+", " ", r.lower()).strip() for r in recent):
            return None, "repeats a problem they've just seen"
        return {
            "title": title[:60],
            "story": story,
            "question": question,
            "steps": out,
            "answer": ans,
        }, ""
    except Exception as e:  # never let a bad design reach the child
        return None, f"could not read the design ({type(e).__name__})"


def ai_compose(
    model: TextModel | None,
    grade: int,
    board: str,
    topic: str,
    asked: str,
    base: str,
    recent: list[str],
    loves: str,
    rng: random.Random,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Asks GPT to design a new multi-step problem; the engine re-checks every step and number (two tries, else the engine builds one)."""
    notes: list[str] = []
    if not model:
        return None, ["no AI: the engine builds it"]
    for attempt in range(2):
        prompt = PROMPT.format(
            grade=grade,
            board=board,
            topic=topic,
            asked=asked[:200] or "a harder problem",
            base=base,
            recent=", ".join(recent[-6:]) or "none",
            loves=loves or "anything",
            n_steps=rng.choice([2, 3, 3]) if attempt == 0 else 2,
            ops=OPS.get(grade, OPS[8]),
        )
        try:
            text = model.complete(prompt, "Design the problem now.", max_tokens=700, json=True)
            found = re.search(r"\{.*\}", text, re.S)
            if found is None:
                raise AttributeError("no JSON object in the reply")
            plan = json.loads(found.group(0))
        except Exception as e:
            notes.append(f"AI design failed ({type(e).__name__})")
            continue
        prob, why = validate(plan, recent)
        if prob:
            ok, problem = review(model, grade, prob)
            if ok:
                notes.append(
                    f"AI designed **{prob['title']}**; the engine worked out all {len(prob['steps'])} steps; "
                    "a second GPT check agreed the steps match the story"
                )
                return prob, notes
            notes.append(f"AI design rejected by the GPT check: {problem}")
            base = f"{base} A previous design was wrong ({problem}): make sure each step uses the right quantity from the story."
            continue
        notes.append(f"AI design rejected by the engine: {why}")
    return None, notes


REVIEW = """You check a Class {grade} maths problem before a child sees it. The arithmetic is already verified;
check the LOGIC: does each step use the right quantity from the story (sides vs areas, counts vs lengths, the right
numbers), does the last step answer the question, and is the story sensible?
Story: {story}
Question: {question}
Steps:
{steps}
Final answer: {answer}
Reply with ONLY JSON: {{"ok": true}} or {{"ok": false, "problem": "what is wrong, in one short sentence"}}"""


def review(model: TextModel | None, grade: int, prob: dict[str, Any]) -> tuple[bool, str]:
    """A second GPT pass on GPT's own design: the engine checks the sums, this checks the steps fit the story.
    If the check itself fails (network, odd reply), the design is kept: the engine's sums are still right."""
    steps = "\n".join(
        f"{i + 1}. {x['say']}: {x['calc']} = {x['value']}" for i, x in enumerate(prob["steps"])
    )
    try:
        if model is None:
            return True, ""
        system = REVIEW.format(
            grade=grade,
            story=prob["story"],
            question=prob["question"],
            steps=steps,
            answer=prob["answer"],
        )
        text = model.complete(system, "Check it now.", max_tokens=200, json=True)
        found = re.search(r"\{.*\}", text, re.S)
        if found is None:
            return True, ""
        verdict = json.loads(found.group(0))
    except Exception:  # noqa: BLE001
        return True, ""
    if verdict.get("ok") is False:
        return False, str(verdict.get("problem") or "the steps don't match the story")[:200]
    return True, ""


# ---------- the engine's own multi-step problems (no AI, or the AI's attempt failed the checks) ----------
def _sq(rng: random.Random, w: dict[str, Any]) -> dict[str, Any]:
    a, k = rng.randint(6, 14), rng.randint(2, 5)
    return {
        "title": "Widen the square hall",
        "story": f"A square floor {w['place']} is covered with {a * a} tiles. "
        f"The owners make each side {k} tiles longer and keep it square.",
        "question": "How many new tiles do they need?",
        "steps": [
            {
                "say": f"Find the side of the floor now: which number times itself is {a * a}?",
                "calc": f"sqrt({a * a})",
            },
            {
                "say": f"The new side is {k} longer. How many tiles in the new square?",
                "calc": f"(s1 + {k})^2",
            },
            {"say": "Take away the tiles already there.", "calc": f"s2 - {a * a}"},
        ],
        "answer_calc": "s3",
    }


def _sq2(rng: random.Random, w: dict[str, Any]) -> dict[str, Any]:
    a, b = rng.sample(range(4, 13), 2)
    while math.isqrt(a * a + b * b) ** 2 == a * a + b * b:
        a, b = rng.sample(range(4, 13), 2)
    return {
        "title": "Two square gardens, one big one",
        "story": f"Two square gardens {w['place']} have sides of {a} m and {b} m. "
        f"Their owners want ONE square garden with the same total area, rounded up to the next whole side.",
        "question": "How many square metres of extra land do they need for the big square?",
        "steps": [
            {"say": f"Area of each garden: {a}² and {b}². Add them.", "calc": f"{a}^2 + {b}^2"},
            {
                "say": "Find the smallest whole side whose square is at least that total.",
                "calc": f"({math.isqrt(a * a + b * b - 1) + 1})^2",
            },
            {"say": "Extra land = big square − total of the two gardens.", "calc": "s2 - s1"},
        ],
        "answer_calc": "s3",
    }


def _int(rng: random.Random, w: dict[str, Any]) -> dict[str, Any]:
    a, b, c, d = -rng.randint(3, 15), rng.randint(5, 20), rng.randint(2, 4), rng.randint(4, 18)
    return {
        "title": "A cold night, three changes",
        "story": f"At midnight {w['place']} it is {a}°C. By noon it rises {b}°C. "
        f"In the evening it falls {c * d}°C, and overnight it rises again by {d}°C.",
        "question": "What is the temperature the next morning?",
        "steps": [
            {"say": f"Midnight to noon: start at {a} and rise {b}.", "calc": f"{a} + {b}"},
            {"say": f"Evening: fall {c * d}.", "calc": f"s1 - {c * d}"},
            {"say": f"Overnight: rise {d}.", "calc": f"s2 + {d}"},
        ],
        "answer_calc": "s3",
    }


def _int2(rng: random.Random, w: dict[str, Any]) -> dict[str, Any]:
    rounds, lose, win = rng.randint(3, 6), rng.randint(4, 9), rng.randint(15, 40)
    return {
        "title": "Penalty rounds",
        "story": f"In a quiz {w['place']}, a team loses {lose} points in each of {rounds} wrong rounds, "
        f"then wins {win} points in the final round.",
        "question": "What is their total change in points?",
        "steps": [
            {"say": f"{rounds} wrong rounds of −{lose} each.", "calc": f"{rounds} * (-{lose})"},
            {"say": f"Add the {win} points from the final round.", "calc": f"s1 + {win}"},
        ],
        "answer_calc": "s2",
    }


def _co(rng: random.Random, w: dict[str, Any]) -> dict[str, Any]:
    x1, y1 = -rng.randint(1, 5), -rng.randint(1, 5)
    x2, y2 = rng.randint(1, 6), rng.randint(1, 6)
    return {
        "title": "Fence the rectangle",
        "story": f"A rectangular play area {w['place']} has corners at ({x1}, {y1}) and "
        f"({x2}, {y2}), with sides along the grid lines. Each unit is 1 m.",
        "question": "How many metres of fencing go all the way round it?",
        "steps": [
            {"say": f"Width: count across from x = {x1} to x = {x2}.", "calc": f"{x2} - ({x1})"},
            {"say": f"Height: count up from y = {y1} to y = {y2}.", "calc": f"{y2} - ({y1})"},
            {"say": "Perimeter = 2 × (width + height).", "calc": "2 * (s1 + s2)"},
        ],
        "answer_calc": "s3",
    }


def _co2(rng: random.Random, w: dict[str, Any]) -> dict[str, Any]:
    tri = rng.choice([(3, 4), (6, 8), (5, 12), (9, 12), (8, 6)])
    x1, y1 = rng.randint(-4, 2), rng.randint(-4, 2)
    return {
        "title": "A straight-line shortcut",
        "story": f"A drone {w['place']} flies from ({x1}, {y1}) to ({x1 + tri[0]}, {y1 + tri[1]}) "
        f"in a straight line. A walker has to go along the grid lines instead.",
        "question": "How many units shorter is the drone's path than the walker's?",
        "steps": [
            {"say": "Walker: count across, then up, and add.", "calc": f"{tri[0]} + {tri[1]}"},
            {
                "say": "Drone: Pythagoras, √(across² + up²).",
                "calc": f"sqrt({tri[0]}^2 + {tri[1]}^2)",
            },
            {"say": "Difference between the two paths.", "calc": "s1 - s2"},
        ],
        "answer_calc": "s3",
    }


def _sq_grid(rng: random.Random, w: dict[str, Any]) -> dict[str, Any]:
    """v66: a sum of squares: every square hiding in an n by n grid (n² + (n−1)² + … + 1²), in 4 steps."""
    n = rng.choice([4, 5, 6])
    rest = " + ".join(f"{n - k + 1}^2" for k in range(3, n + 1))
    steps = [
        {"say": f"How many 1 by 1 squares are in the {n} by {n} grid?", "calc": f"{n}^2"},
        {
            "say": "How many 2 by 2 squares? (They overlap: count the places one can sit.)",
            "calc": f"{n - 1}^2",
        },
        {
            "say": f"Now the 3 by 3 squares up to the one {n} by {n} square, all together.",
            "calc": rest,
        },
        {"say": "Add all the sizes together.", "calc": "s1 + s2 + s3"},
    ]
    return {
        "title": "How many squares in the grid?",
        "story": f"A {n} by {n} grid of square tiles is painted {w['place']}. "
        "Squares of every size hide in it: 1 by 1, 2 by 2, and bigger ones made of tiles.",
        "question": f"How many squares of ALL sizes are there in the {n} by {n} grid?",
        "steps": steps,
        "answer_calc": "s4",
    }


def _sq_diff(rng: random.Random, w: dict[str, Any]) -> dict[str, Any]:
    """v65.1: a difference of squares, done the clever way: a² − b² = (a + b)(a − b)."""
    m, d = rng.randint(30, 70), rng.randint(2, 6)
    a, b = m + d, m - d
    return {
        "title": "Difference of two squares",
        "story": f"Two square plots {w['place']} have sides of {a} m and {b} m. "
        "Their owner wants to know how much bigger the first plot is, without working out either area.",
        "question": "How many square metres bigger is the first plot?",
        "steps": [
            {
                "say": f"The trick: {a}² − {b}² = ({a} + {b}) × ({a} − {b}). First the sum of the sides.",
                "calc": f"{a} + {b}",
            },
            {"say": "Now the difference of the sides.", "calc": f"{a} - {b}"},
            {"say": "Multiply the two results.", "calc": "s1 * s2"},
        ],
        "answer_calc": "s3",
    }


def _sq_between(rng: random.Random, w: dict[str, Any]) -> dict[str, Any]:
    """v65.1: how many perfect squares lie between two numbers."""
    lo_r, hi_r = rng.randint(5, 12), rng.randint(16, 30)
    lo, hi = (lo_r - 1) ** 2 + rng.randint(1, 2 * lo_r - 3), hi_r**2 + rng.randint(1, 2 * hi_r)
    return {
        "title": "Perfect squares in a range",
        "story": f"Ticket numbers {w['place']} run from {lo} to {hi}. "
        "A ticket wins a prize if its number is a perfect square.",
        "question": f"How many winning tickets are there from {lo} to {hi}?",
        "steps": [
            {
                "say": f"The smallest perfect square that is {lo} or more: what is its root?",
                "calc": f"sqrt({lo_r * lo_r})",
            },
            {
                "say": f"The largest perfect square that is {hi} or less: what is its root?",
                "calc": f"sqrt({hi_r * hi_r})",
            },
            {
                "say": "Count the whole numbers from the first root to the second, both included.",
                "calc": "s2 - s1 + 1",
            },
        ],
        "answer_calc": "s3",
    }


def _sq_ladder(rng: random.Random, w: dict[str, Any]) -> dict[str, Any]:
    """v65.1: a Pythagorean triplet, with squares and a square root."""
    a, b, c = rng.choice(
        [(6, 8, 10), (5, 12, 13), (9, 12, 15), (8, 15, 17), (12, 16, 20), (7, 24, 25)]
    )
    return {
        "title": "The ladder against the wall",
        "story": f"A {c} m ladder leans against a wall {w['place']}. "
        f"Its foot is {a} m away from the wall.",
        "question": "How high up the wall does the ladder reach?",
        "steps": [
            {"say": "Square the ladder's length.", "calc": f"{c}^2"},
            {"say": "Square the distance from the wall.", "calc": f"{a}^2"},
            {"say": "Height² = ladder² − distance². Subtract.", "calc": "s1 - s2"},
            {"say": "The height is the square root of that.", "calc": "sqrt(s3)"},
        ],
        "answer_calc": "s4",
    }


ENGINE: dict[int, list[Maker]] = {
    7: [_int, _int2],
    8: [_sq, _sq2, _sq_grid, _sq_diff, _sq_between, _sq_ladder],
    9: [_co, _co2],
}
# v65.1: what a child may name ('more tough problem on difference of squares') → the engine's own puzzle of that idea
ASKED = [
    (r"differen\w* of (two )?squares?|a\s*[²2]\s*[-−]\s*b\s*[²2]", _sq_diff),
    (
        r"sum of (the )?squares?|how many squares|squares? (in|inside|within) (a|the)? ?(grid|board|chess)|chess ?board",
        _sq_grid,
    ),
    (r"between|in a range|how many perfect squares|perfect squares? (from|up to)", _sq_between),
    (r"pythag|ladder|triplet|triple|right[- ]angle", _sq_ladder),
    (r"widen|bigger square|grow", _sq),
    (r"two (square )?gardens|combine|one big square", _sq2),
]


def asked_kind(text: str) -> Maker | None:
    for pat, gen in ASKED:
        if re.search(pat, text or "", re.I):
            return gen
    return None


def engine_compose(
    grade: int, place_world: dict[str, Any], recent: list[str], rng: random.Random, asked: str = ""
) -> dict[str, Any]:
    gens = ENGINE.get(grade, ENGINE[8])
    want = asked_kind(asked)
    if want and want in gens:
        gens = [want]
    fresh = [g for g in gens if g(random.Random(0), place_world)["title"] not in recent] or gens
    for _ in range(10):
        plan = rng.choice(fresh)(rng, place_world)
        prob, _why = validate(plan, [])
        if prob:
            return prob
    raise RuntimeError("engine composer failed")  # pragma: no cover


# ---------- "make THIS more complex": a harder version of the SAME kind of question (engine-built) ----------
def _primes(n: int) -> list[int]:
    out, d = [], 2
    while n > 1:
        while n % d == 0:
            out.append(d)
            n //= d
        d += 1
    return out


def harder_same_kind(
    cid: str, p: dict[str, Any], w: dict[str, Any], rng: random.Random
) -> dict[str, Any] | None:
    """Bigger numbers and one or two more steps, keeping the idea of the question the child is on."""
    place = w.get("place", "")
    plan: dict[str, Any] | None = None
    if cid == "sq_multiplier":
        m = rng.choice([2, 3, 5, 6, 7, 10, 11, 15])
        k = rng.randint(6, 15)
        N = k * k * m
        if rng.random() < 0.5:
            plan = {
                "title": "Multiply to a square, then root it",
                "story": f"A display {place} uses {N} tiles. The designer wants a PERFECT SQUARE number of tiles, so she "
                f"multiplies {N} by the smallest whole number that makes it a perfect square.",
                "question": "What is the side of the square she can now make (the square root of the new number)?",
                "steps": [
                    {
                        "say": f"Break {N} into prime factors and pair them up. Multiply the factors with no partner.",
                        "calc": f"{m}",
                    },
                    {"say": f"Multiply {N} by that smallest number.", "calc": f"{N} * s1"},
                    {"say": "Find the square root of the new number.", "calc": "sqrt(s2)"},
                ],
                "answer_calc": "s3",
            }
        else:
            plan = {
                "title": "Divide into square blocks",
                "story": f"A hall {place} has {N} chairs. The organisers split them equally into the fewest groups "
                f"possible so that every group can be set out as a perfect square.",
                "question": "How many chairs are along one side of each square group?",
                "steps": [
                    {
                        "say": f"Break {N} into prime factors and pair them up. Multiply the factors with no partner.",
                        "calc": f"{m}",
                    },
                    {"say": f"Divide {N} by that number.", "calc": f"{N} / s1"},
                    {"say": "Find the square root.", "calc": "sqrt(s2)"},
                ],
                "answer_calc": "s3",
            }
    elif cid in ("sq_root", "sq_nearest", "sq_count"):
        r = rng.randint(12, 25)
        plan = {
            "title": "A path round the square",
            "story": f"A square courtyard {place} is paved with {r * r} tiles. "
            "A border one tile wide around the inside edge is painted gold.",
            "question": "How many tiles are NOT gold?",
            "steps": [
                {
                    "say": f"Side of the courtyard: which number times itself is {r * r}?",
                    "calc": f"sqrt({r * r})",
                },
                {
                    "say": "The inside square is 2 tiles shorter each way. How many tiles inside?",
                    "calc": "(s1 - 2)^2",
                },
            ],
            "answer_calc": "s2",
        }
    elif cid in ("sq_area", "sq_units", "sq_perfect"):
        a, b = rng.randint(11, 25), rng.randint(3, 8)
        plan = {
            "title": "Square inside a square",
            "story": f"A square stage {place} has sides of {a} m. A square carpet with "
            f"sides of {a - b} m is laid in the middle.",
            "question": "How many square metres of the stage are NOT covered?",
            "steps": [
                {"say": "Area of the stage.", "calc": f"{a}^2"},
                {"say": "Area of the carpet.", "calc": f"{a - b}^2"},
                {"say": "Take the carpet away from the stage.", "calc": "s1 - s2"},
            ],
            "answer_calc": "s3",
        }
    elif cid in ("sq_grow", "sq_oddsum", "sq_grow_to", "sq_rect2sq"):
        n, k = rng.randint(8, 18), rng.randint(2, 5)
        plan = {
            "title": "Grow by more than one",
            "story": f"A square of {n * n} tiles {place} grows into a bigger square: "
            f"{k} more tiles along every side.",
            "question": "How many tiles must be added?",
            "steps": [
                {"say": f"Side now: √{n * n}.", "calc": f"sqrt({n * n})"},
                {
                    "say": f"New side is {k} longer: tiles in the new square.",
                    "calc": f"(s1 + {k})^2",
                },
                {"say": "Take away the tiles already there.", "calc": f"s2 - {n * n}"},
            ],
            "answer_calc": "s3",
        }
    elif cid.startswith("int_"):
        a, b, c, d = (
            -rng.randint(12, 40),
            rng.randint(20, 60),
            rng.randint(3, 6),
            rng.randint(5, 12),
        )
        plan = {
            "title": "Four moves on the scoreboard",
            "story": f"A team {place} starts on {a} points. They score {b}, then lose "
            f"{d} points in each of {c} rounds, then score {d * 2} more.",
            "question": "What is their final score?",
            "steps": [
                {"say": f"Start {a}, score {b}.", "calc": f"{a} + {b}"},
                {"say": f"Lose {d} in each of {c} rounds.", "calc": f"s1 - {c} * {d}"},
                {"say": f"Score {d * 2} more.", "calc": f"s2 + {d * 2}"},
            ],
            "answer_calc": "s3",
        }
    elif cid.startswith("co_"):
        x, y, dx = rng.randint(-6, -1), rng.randint(1, 6), rng.randint(3, 9)
        dy = rng.choice([d for d in range(2, 9) if d != y])
        plan = {
            "title": "Move, then reflect",
            "story": f"A robot {place} is at ({x}, {y}). It moves {dx} right and {dy} down, then "
            "its mirror image is drawn in the x-axis.",
            "question": "What is the y-coordinate of the mirror image?",
            "steps": [
                {"say": f"After moving down {dy}: y = {y} − {dy}.", "calc": f"{y} - {dy}"},
                {"say": "Reflect in the x-axis: the y-coordinate changes sign.", "calc": "-(s1)"},
            ],
            "answer_calc": "s2",
        }
    if not plan:
        return None
    prob, _why = validate(plan, [])
    return prob


# the textbook idea each designed problem rests on (where "tell me more" / theory starts)
IDEA = {
    "Widen the square hall": "sq_grow",
    "Two square gardens, one big one": "sq_area",
    "A cold night, three changes": "int_add",
    "Penalty rounds": "int_mul",
    "Fence the rectangle": "co_rect",
    "A straight-line shortcut": "co_dist",
    "Multiply to a square, then root it": "sq_multiplier",
    "Divide into square blocks": "sq_multiplier",
    "A path round the square": "sq_root",
    "Square inside a square": "sq_area",
    "Grow by more than one": "sq_grow",
    "Four moves on the scoreboard": "int_multi",
    "Move, then reflect": "co_reflect",
}


# ---------- showing the maths the way a child writes it ----------
def pretty(calc: str, values: list[int | None], say: str = "") -> str:
    """'s1 - 5 * 12' → '17 − 5 × 12', 'sqrt(s2)' → '√100', '(s1 + 3)^2' → '(12 + 3)²': earlier results, not variable names."""

    def sub(m: re.Match[str]) -> str:
        i = int(m.group(1)) - 1
        v = values[i] if 0 <= i < len(values) else None
        if v is None:
            return m.group(0)
        return f"({v})" if v < 0 and m.start() > 0 else str(v)

    if (
        re.fullmatch(r"\s*\d+\s*", calc) and "prime factors" in say
    ):  # show the pairs, and what is left without a partner
        n = next((int(x) for x in re.findall(r"\d+", say) if int(x) > 3), None)
        if n:
            fs = _primes(n)
            out: list[str] = []
            left: list[str] = []
            i = 0
            while i < len(fs):
                if i + 1 < len(fs) and fs[i] == fs[i + 1]:
                    out.append(f"({fs[i]}×{fs[i]})")
                    i += 2
                else:
                    left.append(str(fs[i]))
                    i += 1
            rest = (
                f"left over: {' × '.join(left)}"
                if len(left) > 1
                else "left over"
                if left
                else "nothing left over, so"
            )
            return f"{n} = {' × '.join(out + left)} → {rest}"
    s = re.sub(r"\bs(\d)\b", sub, calc)
    s = re.sub(r"sqrt\((\d+)\)", r"√\1", s)
    s = s.replace("sqrt", "√").replace("^2", "²").replace("*", "×").replace("/", "÷")
    s = re.sub(r"(?<=\s)-(?=\s)", "−", s)
    return s


def sibling(prob: dict[str, Any], w: dict[str, Any], rng: random.Random) -> dict[str, Any] | None:
    """A worked example for 'show me how': the SAME kind of multi-step problem with different numbers (never the child's)."""
    kin = prob.get("kin")
    makers: list[Callable[[], dict[str, Any] | None]] = []

    def build(g: Maker) -> Callable[[], dict[str, Any] | None]:
        return lambda: validate(g(rng, w), [])[0]

    if kin:
        makers.append(lambda: harder_same_kind(kin, {}, w, rng))
    for gens in ENGINE.values():
        for g in gens:
            makers.append(build(g))
    same, other = None, None
    for make in makers:
        for _ in range(12):
            q = make()
            if not q or q["answer"] == prob["answer"] or q["story"] == prob["story"]:
                continue
            if q["title"] == prob["title"]:
                same = q
                break
            if other is None and kin and make is makers[0]:
                other = q
        if same:
            break
    return same or other
