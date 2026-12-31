"""Answers the app can give by itself (no AI needed), for the questions children ask most.

  numbers   "what is 7 squared?", "is 50 a perfect square?", "root of 81", "what is -3 + 5?"  -> computed exactly
  glossary  maths from other chapters ("what is a prime number?")                            -> one-line idea + where it comes
  social    "thanks", "ok", "I hate maths"                                                      -> a kind, human reply

Never gives away the answer to the child's own problem before a fair try.

Ported from Quest Companion v68.3 (backend/app/quick_answers.py).
"""

from __future__ import annotations

import math
import random
import re
from collections.abc import Callable
from typing import Any

from app.features.engine.lesson_check import value

GLOSSARY = [
    (
        r"\bprimes?\b",
        "A **prime number** has exactly two factors: 1 and itself, like 2, 3, 5, 7, 11. You'll meet them in Class 6–7 (factors and multiples).",
    ),
    (
        r"\bfractions?\b",
        "A **fraction** is a part of a whole: 3/4 means 3 of 4 equal parts. They show up again in Class 7–8 with integers and rational numbers.",
    ),
    (
        r"\bdecimals?\b",
        "A **decimal** is another way to write a fraction: 0.5 is 5 tenths, which is half.",
    ),
    (
        r"\bpercent(age)?s?\b|%",
        "A **percentage** is 'out of 100': 25% means 25 out of every 100, which is a quarter.",
    ),
    (
        r"\bpythagoras|pythagorean\b",
        "**Pythagoras**: in a right triangle, a² + b² = c² (the two short sides squared add up to the long side squared). Try the Pythagoras board in the Playground!",
    ),
    (
        r"\balgebra\b|\bequations?\b|\bvariables?\b",
        "**Algebra** uses letters for numbers we don't know yet, like x + 3 = 7, so x = 4. Squares and integers are used in it all the time.",
    ),
    (
        r"\bratios?\b",
        "A **ratio** compares amounts: 2 : 3 means for every 2 of one, there are 3 of the other.",
    ),
    (
        r"\bfactors?\b|\bmultiples?\b",
        "**Factors** divide a number exactly (factors of 12: 1, 2, 3, 4, 6, 12). **Multiples** are in its times table (12, 24, 36…).",
    ),
    (
        r"\bperimeter\b",
        "**Perimeter** is the distance all the way around a shape. A 5 by 5 square has perimeter 5 + 5 + 5 + 5 = 20.",
    ),
    (
        r"\bangles?\b",
        "An **angle** is the amount of turn between two lines, measured in degrees. A right angle is 90°.",
    ),
    (
        r"\baverage|mean\b",
        "The **average** (mean): add the numbers, then divide by how many there are. Average of 2, 4, 6 is 12 ÷ 3 = 4.",
    ),
    (
        r"\bcubes?\b",
        "A **cube number** is n × n × n, like 2³ = 8. Squares are flat (rows × columns); cubes add layers.",
    ),
]

SOCIAL = [
    (
        r"^\s*(thanks?|thank you|thx|ty|tysm|dhanyavad|shukriya)\b",
        "You're welcome! 😊 Ready when you are.",
    ),
    (
        r"^\s*(ok(ay)?|cool|nice|great|got it|hmm+|k)\s*[.!]*\s*$",
        "👍 Great. Give your problem a go, or ask me anything about it.",
    ),
    (
        r"\b(i hate maths?|maths? is (boring|stupid|useless)|i'?m bad at maths?|i can'?t do maths?)\b",
        "That's a real feeling, and lots of people have it. 💛 Maths gets easier one small step at a time, and you've already started. "
        "Want me to make it **easier**, or show it a **different way** (animation, picture, textbook)?",
    ),
    (
        r"\b(you'?re (great|awesome|cool)|i like you|good job)\b",
        "Aww, thank you! You're doing the hard part, though. 🙌",
    ),
    (
        r"\bare you (a |an )?(real|human|person|robot|ai|bot|computer|teacher)\b|\bwho (made|built|created) you\b",
        "I'm an **AI maths guide**, not a person. 🤖 I'm here to help you think it through. Your teacher and your family are the "
        "real people to talk to about anything that isn't maths.",
    ),
    (
        r"\b(i hate (this|it|these)|keep (getting|doing) (it|this|them)? ?wrong|i give up|i can'?t do (this|it)|this is (too |so )?hard|"
        r"i'?m (so )?(frustrated|fed up))\b",
        "That's frustrating, I know. 💛 Getting it wrong is part of learning: every wrong try tells us something. Let's make it "
        "**smaller**: tap **I don't get it** for tiny steps, or say **easier one** and we'll build back up.",
    ),
]

JOKES = [
    "Why was the equals sign so humble? Because it knew it wasn't **less than** or **greater than** anyone. 😄",
    "Why did the square root of 64 smile? Because it was feeling **great** (8)! 😄",
    "Why don't squares ever argue? Their sides are always **equal**. 😄",
]


def beyond(low: str, ctx: dict[str, Any] | None, safe: Callable[[Any, str], str]) -> str | None:
    """Questions just beyond the lesson, answered exactly (numbers from Python, never the child's own answer)."""
    if re.search(
        r"\broots? of (a |an )?(negative|minus)|(square )?roots? of -\s*\d|√\s*\(?-\s*\d|sqrt\s*\(?-\s*\d|negative numbers? (have|has) (a )?(square )?roots?",
        low,
    ):
        return (
            "Nice thinking! A square root asks *which number times itself* makes it. But a number times itself is **never "
            "negative**: 5 × 5 = 25 and (−5) × (−5) = **+25** too. So in Class 8 maths, a negative number has **no square root**. "
            "(In Class 11 you'll meet *imaginary numbers*, invented exactly for this!)"
        )
    m = re.search(r"\bcube roots? of (\d+)|∛\s*(\d+)", low)
    if m:
        n = int(m.group(1) or m.group(2))
        r = round(n ** (1 / 3))
        if r**3 == n:
            return safe(
                r,
                f"∛{n} = **{r}**, because {r} × {r} × {r} = {n}. A square root uses **two** equal numbers; a cube root uses **three**.",
            )
        lo = int(n ** (1 / 3))
        return f"{n} isn't a perfect cube: {lo}³ = {lo**3} and {lo + 1}³ = {(lo + 1) ** 3}, so ∛{n} is between **{lo}** and **{lo + 1}**."
    if re.search(r"\bcube roots?\b", low):
        return (
            "A **cube root** asks: *which number, used three times, multiplies to make this?* ∛27 = **3** because 3 × 3 × 3 = 27. "
            "Square root: 2 equal numbers (side of a square). Cube root: 3 equal numbers (side of a cube, like a Rubik's cube)."
        )
    if re.search(
        r"\bdifference between (a )?squares? (number )?and (a )?(square )?roots?|\bsquares? (vs|versus|or) (square )?roots?|square and square root (are|is) (same|different)",
        low,
    ):
        return (
            "They're **opposites**. **Squaring** goes side → tiles: a side of 6 makes 6 × 6 = **36** tiles. "
            "A **square root** goes tiles → side: 36 tiles make a square with side √36 = **6**. Same picture, read the other way."
        )
    m = re.search(
        r"\bcan (a |any )?(perfect )?squares?( numbers?)? (ever )?end (in|with) (a |an )?(\d)\b",
        low,
    ) or re.search(r"\b(do|does|can) (any )?squares? end (in|with) (a |an )?(\d)\b", low)
    if m:
        d = int(m.group(m.lastindex or 0))
        ok = d in (0, 1, 4, 5, 6, 9)
        ex = {
            0: "10² = 100",
            1: "9² = 81",
            4: "8² = 64",
            5: "15² = 225",
            6: "4² = 16",
            9: "7² = 49",
        }
        return (
            f"{'Yes' if ok else 'No, never'}! Only the **last digit** matters: 0², 1², … 9² end in 0, 1, 4, 9, 6, 5, 6, 9, 4, 1. "
            + (
                f"So a square can end in {d}, like {ex[d]}."
                if ok
                else f"So no square ends in **{d}**. Handy trick: a number ending in 2, 3, 7 or 8 can't be a perfect square."
            )
        )
    if re.search(
        r"\b(minus|negative) (times|×|x|into|multiplied by) (a )?(minus|negative)|\b(-|−)\s*\d+\s*(×|x|\*|times)\s*\(?(-|−)\s*\d+",
        low,
    ) and re.search(r"\bwhy\b|\bhow come\b|\bpositive\b|\bplus\b", low):
        return (
            "Look at the pattern: 3 × (−2) = −6, 2 × (−2) = −4, 1 × (−2) = −2, 0 × (−2) = 0. Each time the first number goes **down by 1**, "
            "the answer goes **up by 2**. Keep going: (−1) × (−2) = **+2**, (−2) × (−2) = **+4**. So minus × minus has to be plus. "
            "Another way: the minus sign means *the opposite*, and the opposite of the opposite is where you started."
        )
    if re.search(r"\b(divided by|divide by|÷|/)\s*(zero|0)\b|\bdivid\w* (by|with) (zero|0)\b", low):
        return (
            "You **can't divide by 0**: it's *undefined*. Division asks *how many 0s make the number?* 0 + 0 + 0 … never reaches −5 "
            "(or any number except 0), however many you add. That's why calculators say **Error**."
        )
    if re.search(
        r"\bis (0|zero) (a )?(positive|negative)|\b(0|zero) (is )?(positive or negative|negative or positive)",
        low,
    ):
        return "**Neither!** 0 is the dividing line: numbers to its right are positive, numbers to its left are negative. 0 itself is neither."
    m = re.search(
        r"distance (?:between|from) \(?\s*(-?\d+)\s*,\s*(-?\d+)\s*\)?\s*(?:and|to) \(?\s*(-?\d+)\s*,\s*(-?\d+)\s*\)?",
        low,
    )
    if m:
        x1, y1, x2, y2 = map(int, m.groups())
        dx, dy = abs(x2 - x1), abs(y2 - y1)
        d2 = dx * dx + dy * dy
        r = math.isqrt(d2)
        if dx == 0 or dy == 0:
            return safe(
                dx + dy,
                f"They're on the same {'vertical' if dx == 0 else 'horizontal'} line, so just count: the distance is **{dx + dy}**.",
            )
        exact = f"**{r}**" if r * r == d2 else f"√{d2} ≈ **{d2**0.5:.1f}**"
        return safe(
            r if r * r == d2 else None,
            f"Make a right triangle: {dx} across and {dy} up. Pythagoras: distance² = {dx}² + {dy}² = "
            f"{dx * dx} + {dy * dy} = {d2}, so the distance = {exact}.",
        )
    if re.search(
        r"\bwhy (do we|do you|is it) (write|put|say|go) x first|\bwhy (is|does) x (come )?(go )?first|\bwhy x (then|before) y",
        low,
    ):
        return (
            "It's an agreement everyone uses, so a point means the same thing everywhere: **across first (x), then up or down (y)**. "
            "Like a lift: first walk *along* the corridor to the right flat, then go *up* to the floor. Swap them and you land somewhere else!"
        )
    if re.search(
        r"\b(forgot|forget|remind me) what (a |an )?square( number)? (is|means)|\bwhat (is|are) (a )?square numbers?\b|\bwhat does squared? mean",
        low,
    ):
        return (
            "A **square number** is a number times itself: 4 × 4 = **16**, so 16 is a square number. It's called *square* because "
            "that many tiles make a perfect square: 16 tiles make a 4 by 4 square. Squares: 1, 4, 9, 16, 25, 36…"
        )
    if re.search(
        r"\b(become|be) an? \w+|\bcareers?\b|\bjobs?\b|\bwhen i grow up\b", low
    ) and re.search(r"\bmaths?\b", low):
        return (
            "Yes! Game designers use **coordinates** to place every character, **negative numbers** for moving left or down, and "
            "**squares and square roots** for distances and areas. Engineers, doctors, pilots, cricket analysts and app makers use them too."
        )
    if re.search(
        r"\bwho (invented|discovered|found|came up with|made up)\b|\bhistory of\b|\bwhen (was|were) .* (invented|discovered)\b",
        low,
    ):
        return (
            "People have used squares and square roots for about **4,000 years**. A Babylonian clay tablet shows √2 worked out very "
            "accurately. In India, the **Sulba Sutras** (rules for building fire altars) used √2, and **Aryabhata** (around 499 CE) "
            "described a method for finding square roots. Negative numbers were written about by **Brahmagupta** (628 CE)."
        )
    if re.search(r"\bjoke\b|make me laugh|something funny", low):
        return JOKES[len(low) % len(JOKES)]
    if re.search(
        r"why (is it|is this|are they|do we|do they)? ?call(ed)? .{0,20}squar|why .{0,10}called (a )?squar",
        low,
    ):
        return (
            "Because the number makes a **square shape**! 3² = 9 tiles fit in a 3 by 3 square; 5² = 25 tiles in a 5 by 5 square. "
            "That's why n × n is read *n squared*, and the side of the square is its *square root*."
        )
    m = re.search(
        r"\bsquare (\d{2,3}) (quickly|fast|in my head|mentally|easily)|(?:quick|fast|easy) way to square (\d{2,3})",
        low,
    )
    if m:
        n = int(m.group(1) or m.group(3))
        base = round(n, -1) if n < 100 else round(n, -2)
        b = n - base
        if b == 0:
            base, b = n - 5, 5
        return safe(
            n * n,
            f"Split it: {n} = {base} {'+' if b > 0 else '−'} {abs(b)}. Then ({base} {'+' if b > 0 else '−'} {abs(b)})² = "
            f"{base}² {'+' if b > 0 else '−'} 2 × {base} × {abs(b)} + {abs(b)}² = {base * base} {'+' if b > 0 else '−'} "
            f"{2 * base * abs(b)} + {b * b} = **{n * n}**.",
        )
    return None


# Square roots of decimals: the steps go on the board (a small worked method, never the child's own answer).
DEC_PRACTICE = [
    ("1.69", "1.3"),
    ("1.21", "1.1"),
    ("0.64", "0.8"),
    ("0.81", "0.9"),
    ("2.56", "1.6"),
    ("1.96", "1.4"),
    ("0.25", "0.5"),
]


def practice_question(
    text: str, shown: str = "", secret: str | None = None, rng: random.Random | None = None
) -> dict[str, Any] | None:
    """A 'try one yourself' question for an idea explained on the board (beyond their own problem), marked by the engine."""
    low = (text or "").lower()
    if re.search(r"\broots?\b|√|sqrt", low) and (
        re.search(r"\d*\.\d+", low) or re.search(r"\bdecimals?\b|\bpoint\b", low)
    ):
        pool = [
            p for p in DEC_PRACTICE if p[0] not in shown and p[1] not in shown and p[1] != secret
        ]
        sq, root = (rng.choice(pool) if rng else pool[0]) if pool else DEC_PRACTICE[0]
        return {
            "q": f"What is **√{sq}**?",
            "answer": root,
            "kind": "decimal root",
            "right": f"Yes! √{sq} = **{root}**, because {root} × {root} = {sq}. ✅ You've got the method!",
            "wrong": f"Not quite. Check by squaring: your answer × your answer should give **{sq}**. Take the point away "
            f"({sq.replace('.', '').lstrip('0')}), find its root, then put the point back with half the decimal places.",
        }
    return None


DEC_EXAMPLES = [
    ("2.25", "225", 15, "1.5"),
    ("1.44", "144", 12, "1.2"),
    ("0.49", "49", 7, "0.7"),
    ("0.36", "36", 6, "0.6"),
]


def decimal_root(text: str, ctx: dict[str, Any] | None) -> tuple[str, list[str]] | None:
    """'How do I find the square root of a decimal?' / 'root of 2.25' -> (what to say, board lines)."""
    low = (text or "").lower()
    m = re.search(r"(\d*\.\d+)", low)
    if not (
        re.search(r"\broots?\b|√|sqrt", low) and (m or re.search(r"\bdecimals?\b|\bpoint\b", low))
    ):
        return None
    secret = (
        str((ctx or {}).get("facts", {}).get("answer", ""))
        if ctx and not ctx.get("reveal_allowed")
        else None
    )
    if m:
        d = m.group(1)
        d = "0" + d if d.startswith(".") else d
        places = len(d.split(".")[1])
        whole = int(d.replace(".", ""))
        if places % 2:  # 0.9 -> 0.90: even number of decimal places first
            d, whole, places = d + "0", whole * 10, places + 1
        r = math.isqrt(whole)
        half = places // 2
        if r * r == whole:
            root = f"{r / 10**half:.{half}f}"
            if secret and secret in (
                str(r),
                str(whole),
            ):  # it would give their answer away: same method, another number
                alt = next(
                    (e for e in DEC_EXAMPLES if secret not in (str(e[1]), str(e[2])) and e[0] != d),
                    None,
                )
                if not alt:
                    return (
                        "That one uses the answer to **your** problem, so try it after you've solved yours! 😉 "
                        "The method: remove the point, find the root, put the point back.",
                        [],
                    )
                other = decimal_root(f"root of {alt[0]}", ctx)
                assert other is not None  # a decimal from DEC_EXAMPLES always has a method
                say, lines = other
                return (
                    "That one would give away **your** problem's answer, so here's the same method with **"
                    + alt[0]
                    + "** instead. "
                    + say.split(". ", 1)[-1],
                    lines,
                )
            lines = [
                f"Count the decimal places: **{d}** has {places}, so think of it as {whole} ÷ {10**places}",
                f"Root of the top: √{whole} = **{r}** (because {r} × {r} = {whole})",
                f"Root of the bottom: √{10**places} = **{10**half}**",
                f"So √{d} = {r} ÷ {10**half} = **{root}**",
                f"Check: {root} × {root} = {d} ✓",
            ]
            return (
                f"Great question! Square roots of decimals work just like whole numbers: take the point away, find the root, "
                f"then put the point back with **half** as many decimal places. Here's √{d}, step by step on the board.",
                lines,
            )
        lo, hi = r / 10**half, (r + 1) / 10**half
        return (
            f"**{d}** isn't a perfect square, so its root isn't a neat decimal. It's between **{lo:.{half}f}** and **{hi:.{half}f}**, "
            f"because {lo:.{half}f}² = {(r * r) / 10**places:g} and {hi:.{half}f}² = {((r + 1) ** 2) / 10**places:g}.",
            [],
        )
    ex = next(
        (e for e in DEC_EXAMPLES if not secret or secret not in (str(e[1]), str(e[2]))),
        DEC_EXAMPLES[0],
    )
    d, digits, r, root = ex
    lines = [
        "**Step 1:** count the decimal places. It must be an even number (2.25 has 2 ✓; 0.9 → write 0.90)",
        f"**Step 2:** remove the point: {d} → **{digits}**",
        f"**Step 3:** find the root of the whole number: √{digits} = **{r}**",
        f"**Step 4:** put the point back with **half** the places: {r} → **{root}**",
        f"**Check:** {root} × {root} = {d} ✓",
    ]
    return (
        "Great question! A decimal's square root works like a whole number's: take the point away, find the root, "
        "then put the point back with **half** as many decimal places. Here it is with "
        + d
        + ", on the board.",
        lines,
    )


def _square_lines(sq: list[tuple[int, int]], secret: str | None) -> list[str]:
    """Rows of 8 squares. The child's own unsolved answer is hidden (it's theirs to find)."""

    def hide(k: int, v: int) -> str:
        return (
            "**?** (yours to find!)"
            if secret is not None and (str(v) == secret or str(k) == secret)
            else str(v)
        )

    lines = []
    for i in range(0, len(sq), 8):
        chunk = sq[i : i + 8]
        lines.append(
            f"**{chunk[0][0]}² to {chunk[-1][0]}²:** " + ", ".join(hide(k, v) for k, v in chunk)
        )
    return lines


def method(text: str, ctx: dict[str, Any] | None) -> dict[str, Any] | None:
    """Questions whose answer is a little method: shown on the board, step by step, with an offer to try one.
    Returns {say, lines, shape} (shape = the kind of question to offer next), or None."""
    low = (text or "").lower()
    secret = (
        str((ctx or {}).get("facts", {}).get("answer", ""))
        if ctx and not ctx.get("reveal_allowed")
        else None
    )
    dr = decimal_root(text, ctx)
    if dr:
        return {"say": dr[0], "lines": dr[1], "shape": None}
    # "list all squares till 1000", "write the square numbers from 1 to 20", "show me squares up to 100"
    m = re.search(
        r"\b(?:list|show|write|give|tell|print|name|what are)\b.{0,25}?\b(?:perfect )?squares?(?: numbers?)?\b.{0,12}?"
        r"(?:(?:between|from)\s*(\d+)\s*(?:and|to|-)\s*(\d+)|(?:till|until|up ?to|upto|to|below|under|less than|within)\s*(\d+))",
        low,
    )
    sides = re.search(
        r"\bsquares? of (?:the )?(?:numbers? |first )?(?:(\d+)\s*(?:to|-|and)\s*)?(\d+)\b", low
    )
    if m and not re.search(r"\broots?\b", low) and not sides:
        a, b = (int(m.group(1)), int(m.group(2))) if m.group(1) else (1, int(m.group(3)))
        a, b = min(a, b), max(a, b)
        if re.search(r"below|under|less than", low):
            b -= 1
        b = min(b, 10000)
        first, last = math.isqrt(max(a, 1) - 1) + 1, math.isqrt(b)
        sq = [(k, k * k) for k in range(first, last + 1)]
        if not sq:
            return {
                "say": f"There are no square numbers from {a} to {b}.",
                "lines": [],
                "shape": None,
            }
        lines = _square_lines(sq, secret)
        lines.append(
            f"That's **{len(sq)}** square numbers from {a} to {b} (sides {first} to {last})"
        )
        return {
            "say": f"Here are all the square numbers from {a} to {b}, written on the board: there are **{len(sq)}** of them. "
            "Notice how the gaps grow by 2 each time (3, 5, 7…). Want a counting question to try? Say *yes*.",
            "lines": lines,
            "shape": "sq_count",
        }
    if (
        sides
        and re.search(r"\b(list|show|write|give|tell|print|what are)\b", low)
        and not re.search(r"\broots?\b", low)
    ):
        a, b = int(sides.group(1) or 1), int(sides.group(2))
        a, b = max(1, min(a, b)), min(max(a, b), 100)
        sq = [(k, k * k) for k in range(a, b + 1)]
        return {
            "say": f"Here are the squares of {a} to {b} on the board. Each one is the number times itself.",
            "lines": _square_lines(sq, secret),
            "shape": "sq_area",
        }
    m = re.search(
        r"how many (?:perfect )?squares?(?: numbers?)?(?: are)?(?: there)?(?: are)?\s*(?:between|from|in)\b[^\d]{0,30}?(\d+)\s*(?:and|to|-)\s*(\d+)",
        low,
    ) or re.search(
        r"how many (?:perfect )?squares?(?: numbers?)?(?: are there)?\s*(?:up ?to|upto|within|below|under|less than|till|until|to|in)\s*(?:the first\s*)?(\d+)()",
        low,
    )
    if m:
        a, b = (int(m.group(1)), int(m.group(2))) if m.group(2) else (1, int(m.group(1)))
        a, b = min(a, b), max(a, b)
        if "below" in low or "under" in low or "less than" in low:
            b -= 1
        first, last = math.isqrt(max(a, 1) - 1) + 1, math.isqrt(b)
        n = max(0, last - first + 1)
        if secret and secret == str(n):
            return {
                "say": "That's the answer to **your** problem, so I'll keep it for you to find! 😉 Count the sides from the first square to the last.",
                "lines": [],
                "shape": None,
            }
        listing = (
            ", ".join(str(k * k) for k in range(first, last + 1))
            if n <= 16
            else f"{first * first}, {(first + 1) ** 2}, …, {last * last}"
        )
        lines = [
            f"The first square from {a} is **{first} × {first} = {first * first}**",
            f"The last square up to {b} is **{last} × {last} = {last * last}**",
            f"Squares: {listing}",
            f"Count the sides {first} to {last}: **{n}** square numbers",
        ]
        return {
            "say": f"Nice question! Count the **sides**, not the squares: from {first}² to {last}². There are **{n}** square numbers"
            f" from {a} to {b}. Want one like this to try? Say *yes*.",
            "lines": lines,
            "shape": "sq_count",
            "params": {"a": a, "b": b},
        }  # the picture draws THIS question (not the child's problem)
    m = re.search(r"(?:last|unit|units|ones) digit of (\d+)\s*(?:squared|²|\^ ?2)?", low)
    if m:
        n = int(m.group(1))
        u = n % 10
        ans = n * n % 10
        if secret and secret == str(ans):
            return {
                "say": "That's the answer to **your** problem, so I'll keep it for you to find! 😉 Square just the last digit.",
                "lines": [],
                "shape": None,
            }
        return {
            "say": f"Only the last digit matters! {n} ends in {u}, and {u} × {u} = {u * u}, so {n}² ends in **{ans}**. Want one to try? Say *yes*.",
            "lines": [
                f"{n} ends in **{u}**",
                f"{u} × {u} = **{u * u}**",
                f"So {n}² ends in **{ans}**",
            ],
            "shape": "sq_units",
            "params": {"n": n} if 10 <= n <= 999 else None,
        }
    m = re.search(r"1\s*\+\s*3\s*\+\s*5\s*\+.*?(\d+)\s*\??\s*$", low)
    if m and int(m.group(1)) % 2:
        last = int(m.group(1))
        k = (last + 1) // 2
        if secret and secret == str(k * k):
            return {
                "say": "That's the answer to **your** problem, so I'll keep it for you to find! 😉 Count the odd numbers first.",
                "lines": [],
                "shape": None,
            }
        return {
            "say": f"There's a beautiful shortcut: the first n odd numbers always add up to n × n. Here n = {k}, so the sum is **{k * k}**. Want one to try? Say *yes*.",
            "lines": [
                f"Odd numbers from 1 to {last}: **{k}** of them",
                "1 = 1, 1 + 3 = 4, 1 + 3 + 5 = 9: always a square!",
                f"So the sum is {k} × {k} = **{k * k}**",
            ],
            "shape": "sq_oddsum",
        }
    return None


def _num(m: str) -> int:
    return int(m.replace("−", "-"))


def answer(text: str, ctx: dict[str, Any] | None) -> str | None:
    """Built-in answers. Whatever they say, the child's own unsolved answer never appears: it's shown as '?'."""
    out = _answer(text, ctx)
    secret = (
        str((ctx or {}).get("facts", {}).get("answer", ""))
        if ctx and not ctx.get("reveal_allowed")
        else None
    )
    return hide_secret(out, secret) if out else out


def hide_secret(text: str, secret: str | None) -> str:
    """Hide the child's own answer. One-digit answers appear everywhere ('2 equal numbers'), so only 2+ digits are hidden;
    the built-in answers never state a one-digit answer as a result (the safe() check covers that)."""
    pm = re.fullmatch(r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)", secret or "")
    if pm:  # a point: swap it (and its mirror, so '(3, 5) and (5, 3) are different' stays true) for another pair
        a, b = int(pm.group(1)), int(pm.group(2))
        p, q = next(
            (x, y)
            for x, y in ((2, 7), (4, 1), (6, 2), (1, 8))
            if {x, y} != {a, b} and (x, y) != (a, b)
        )
        swap = {(a, b): (p, q), (b, a): (q, p)}
        return re.sub(
            r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)",
            lambda m: (
                "({}, {})".format(*swap[(int(m.group(1)), int(m.group(2)))])
                if (int(m.group(1)), int(m.group(2))) in swap
                else m.group(0)
            ),
            text,
        )
    if not secret or not re.fullmatch(r"-?\d{2,}", secret):
        return text
    return re.sub(rf"(?<![\d.\-]){re.escape(secret)}(?!\.?\d)", "?", text)


def _answer(text: str, ctx: dict[str, Any] | None) -> str | None:
    """Instant, engine-written answers to common questions (checking, why, definitions, social chat) before any AI."""
    t = (text or "").strip()
    low = t.lower()
    for rx, reply in SOCIAL:
        if re.search(rx, low):
            return reply
    if re.search(r"\bhow (do|can|should) i (check|know|be sure)\b|\bcheck my answer\b", low):
        return (
            "Great habit! ✅ **Check by going backwards:** put your answer back into the story and see if it fits. "
            "Squares: does rows × columns give it? Integers: count back on the number line. Coordinates: walk back from the point to (0, 0)."
        )
    if re.search(
        r"\b(maths?|algebra|geometry|arithmetic)\b.*\b(homework|question|problem|sum|test|exam)\b|\b(homework|question)\b.*\b(maths?|algebra)\b",
        low,
    ):
        return (
            "Yes, maths homework is my favourite! 📚 Type the question here and we'll work through it **step by step**: "
            "I'll guide you, not just give the answer. I'm strongest on integers, squares and coordinates."
        )
    secret = (
        str((ctx or {}).get("facts", {}).get("answer", ""))
        if ctx and not ctx.get("reveal_allowed")
        else None
    )

    def safe(result: Any, line: str) -> str:
        if secret is not None and str(result) == secret:
            return "Ooh, that's the answer to **your** problem, so I'll keep it for you to find! 😉 Want a **hint** instead?"
        return line

    out = beyond(low, ctx, safe)
    if out:
        return out

    m = re.search(r"(-?\d+)\s*(?:squared|\^\s*2|²)|square of (-?\d+)", low)
    if m:
        n = _num(m.group(1) or m.group(2))
        return safe(n * n, f"{n} squared = {n} × {n} = **{n * n}**.")
    m = re.search(r"\bis (\d+) a (?:perfect )?square", low)
    if m:
        n = int(m.group(1))
        r = math.isqrt(n)
        if r * r == n:
            return safe(r, f"Yes! **{n}** is a perfect square: {r} × {r} = {n}.")
        return f"No, **{n}** isn't a perfect square: {r} × {r} = {r * r} and {r + 1} × {r + 1} = {(r + 1) ** 2}, so it's in between."
    md = method(t, ctx)
    if md:
        said: str = md["say"]
        return said
    m = re.search(
        r"(?:square ?)?root(?: of)? (\d+)(?![.\d])|√\s*(\d+)(?![.\d])|sqrt\s*\(?(\d+)(?![.\d])", low
    )
    if m:
        n = int(next(g for g in m.groups() if g))
        r = math.isqrt(n)
        if r * r == n:
            return safe(r, f"√{n} = **{r}**, because {r} × {r} = {n}.")
        est = min((r + k / 10 for k in range(11)), key=lambda x: abs(x * x - n))
        return (
            f"{n} isn't a perfect square, so √{n} is between **{r}** and **{r + 1}** ({r}² = {r * r}, {r + 1}² = {(r + 1) ** 2}). "
            f"It's closer to {r if n - r * r < (r + 1) ** 2 - n else r + 1}: about **{est:.1f}** ({est:.1f}² = {est * est:.2f})."
        )
    m = re.search(
        r"(?:what(?:'s| is)|calculate|work out|solve)\s+([-−\d\s+×x*/÷().]+?)\s*\??\s*$", low
    )
    if m and re.search(r"\d\s*[-−+×x*/÷]\s*\(?-?\d", m.group(1)):
        v = value(m.group(1))
        if v is not None and float(v).is_integer():
            v = int(v)
            return safe(v, f"{m.group(1).strip()} = **{v}**.")
    if re.search(r"\b(what|how|why|explain|tell me)\b", low):
        for rx, reply in GLOSSARY:
            if re.search(rx, low):
                return reply
    return None
