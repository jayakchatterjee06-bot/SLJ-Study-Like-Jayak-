"""One question, four options, made and marked by the engine ('give me 4 options and I'll pick the right one').
Wrong options are the real mistakes children make (doubling instead of squaring, a misplaced decimal point...),
so a wrong pick gets a reply about THAT mistake. Also squares and square roots of decimals, which the lesson
topics don't cover yet.

Ported from Quest Companion v68.3 (backend/app/mcq.py).
"""

from __future__ import annotations

import random
import re
from collections.abc import Callable
from decimal import Decimal
from typing import Any, cast

MCQ_REQ = re.compile(
    r"\b(\d|two|three|four|five)\s*(options?|choices?)\b|\boptions?\b|\bchoices?\b|\bmcqs?\b|multiple[- ]choice|"
    r"\b(choose|select|pick) (the|one|from|correct|right)\b",
    re.I,
)
DECIMAL = re.compile(r"\bdecimals?\b|\d\.\d", re.I)
SQUARE = re.compile(r"\bsquar(e|ed|es|ing)\b|²", re.I)
ROOT = re.compile(r"\broots?\b|√", re.I)
ASK = re.compile(
    r"\b(give me|i want|ask me|make me|try one|let me try|a question|questions? (on|about)|problems? (on|about)|practi[cs]e|quiz me|test me|"
    r"another one|one more)\b",
    re.I,
)
MANY = re.compile(
    r"\b([2-9]|\d\d|two|three|five|six|seven|eight|nine|ten) (\w+ )?(mcqs?|questions|problems|sums)\b",
    re.I,
)
LETTERS = "ABCD"


def fmt(x: Decimal | float | int) -> str:
    d = Decimal(str(x)).normalize()
    s = format(d, "f")
    return s.rstrip("0").rstrip(".") if "." in s else s


def _places(d: Decimal) -> int:
    return max(0, -cast("int", d.normalize().as_tuple().exponent))


def decimal_square(
    rng: random.Random, given: Decimal | None = None, root: bool = False
) -> dict[str, Any]:
    """A four-option question on squaring (or rooting) a decimal, with mix-up options (place value, doubling)."""
    d = given or Decimal(
        rng.choice(
            [
                "0.2",
                "0.3",
                "0.4",
                "0.5",
                "0.6",
                "0.7",
                "0.8",
                "0.9",
                "1.1",
                "1.2",
                "1.3",
                "1.4",
                "1.5",
                "1.6",
                "2.1",
                "2.5",
                "0.05",
                "0.11",
                "0.12",
                "0.15",
            ]
        )
    )
    sq = d * d
    k = _places(d)
    digits = int(str(d).replace(".", "").lstrip("0") or "0")
    if root:
        q = f"What is √{fmt(sq)}?"
        right = fmt(d)
        wrong = {
            fmt(
                sq / 2
            ): f"That's {fmt(sq)} ÷ 2. A square root is the number that times itself gives {fmt(sq)}.",
            fmt(
                d * 10
            ): f"Check the decimal point: {fmt(d * 10)} × {fmt(d * 10)} = {fmt(d * d * 100)}, not {fmt(sq)}.",
            fmt(
                d / 10
            ): f"Check the decimal point: {fmt(d / 10)} × {fmt(d / 10)} = {fmt(d * d / 100)}, not {fmt(sq)}.",
        }
        explain = (
            f"Ignore the point: √{digits * digits} = {digits}. {fmt(sq)} has {2 * k} decimal place{'s' if 2 * k > 1 else ''}, "
            f"so the root has half as many ({k}): **{right}**. Check: {right} × {right} = {fmt(sq)} ✓"
        )
    else:
        q = f"What is {fmt(d)}²?"
        right = fmt(sq)
        wrong = {
            fmt(d * 2): f"That's {fmt(d)} × 2 (doubling). Squaring means {fmt(d)} × {fmt(d)}.",
            fmt(sq * 10): f"Count the decimal places: {fmt(d)} has {k}, so {fmt(d)}² has {2 * k}.",
            fmt(
                sq / 10
            ): f"Count the decimal places: {fmt(d)} has {k}, so {fmt(d)}² has {2 * k}, not {2 * k + 1}.",
        }
        if k == 1 and d >= 1:  # 1.2² → 1.4: each digit squared on its own
            a, b = str(d).split(".")
            wrong[f"{int(a) ** 2}.{int(b) ** 2}"] = (
                "You squared each digit on its own. Square the whole number: multiply it by itself."
            )
        explain = (
            f"{fmt(d)}² = {fmt(d)} × {fmt(d)}. Ignore the point: {digits} × {digits} = {digits * digits}. "
            f"{fmt(d)} has {k} decimal place{'s' if k > 1 else ''}, so the answer has {2 * k}: **{right}**."
        )
    return _pack(q, right, wrong, explain, rng, kind="decimal_root" if root else "decimal_square")


def _pack(
    q: str, right: str, wrong: dict[str, str], explain: str, rng: random.Random, kind: str
) -> dict[str, Any]:
    """Builds the four options (right one + mix-ups, padded with near misses), shuffled."""
    opts = [right] + [w for w in wrong if w != right][:3]
    n = 1
    while len(set(opts)) < 4:  # fill with a near miss if needed
        try:
            cand = fmt(Decimal(right) + n)
        except Exception:  # noqa: BLE001
            cand = f"{right}{n}"
        if cand not in opts:
            opts.append(cand)
            wrong.setdefault(cand, "Close, but check your working again.")
        n += 1
    opts = list(dict.fromkeys(opts))[:4]
    rng.shuffle(opts)
    return {
        "q": q,
        "options": opts,
        "right": right,
        "why": {w: wrong.get(w, "") for w in opts if w != right},
        "explain": explain,
        "kind": kind,
        "tries": 0,
    }


def from_concept(
    cid: str,
    spec: Any,
    misconceptions: dict[str, str],
    facts_of: Callable[[Any], dict[str, Any]],
    question_of: Callable[[Any], str | None],
    rng: random.Random,
    avoid: str | None,
) -> dict[str, Any] | None:
    """A four-option question for the topic on screen: the wrong options are this topic's known mistakes."""
    if spec.kind != "number":
        return None
    for _ in range(30):
        p = spec.pick(2, rng)
        ans = spec.answer(p)
        if avoid is None or str(ans) != avoid:
            break
    facts = facts_of(p)
    wrong: dict[str, str] = {}
    for mid, v in spec.wrong(p).items():
        if v is not None and v != ans and fmt(v) not in wrong:
            msg = misconceptions.get(mid, "")
            for k_, val in facts.items():
                msg = msg.replace("{" + k_ + "}", str(val))
            wrong[fmt(v)] = msg if "{" not in msg else "Check your working again."
    q = question_of(p)
    if not q:
        return None
    steps = facts.get("_steps") or ""
    return _pack(
        q, fmt(ans), wrong, steps or f"The answer is **{fmt(ans)}**.", rng, kind=f"concept:{cid}"
    )


def pick_option(m: dict[str, Any], text: str) -> str | None:
    """Which option did the child choose? The chip text ('B. 1.44'), the letter ('b'), or the number itself."""
    options: list[str] = m["options"]
    t = text.strip().rstrip(".!").strip()
    lm = re.fullmatch(r"\(?([a-dA-D])\)?(?:[.)]\s*.*)?", t)
    if lm:
        return options[LETTERS.index(lm.group(1).upper())]
    nums = re.findall(r"-?\d+(?:\.\d+)?", t)
    if len(nums) == 1 and len(t.split()) <= 3:  # '1.44', 'it is 1.44': not 'give me 4 options'
        for o in options:
            try:
                if Decimal(o) == Decimal(nums[0]):
                    return o
            except Exception:  # noqa: BLE001
                continue
    return None


def labels(m: dict[str, Any]) -> list[str]:
    return [f"{LETTERS[i]}. {o}" for i, o in enumerate(m["options"])]
