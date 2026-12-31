"""A picture from a word problem's own words: 'a square stage with sides of 24 m ... a square carpet with sides of 17 m
in the middle' → a big square with a smaller one inside it, drawn to scale, the uncovered part shaded.
Only the sizes the story states are drawn; the answer is never written on the picture.

Ported from Quest Companion v68.3 (backend/app/scene.py).
"""

from __future__ import annotations

import re
from typing import Any

NUM = r"(\d+(?:\.\d+)?)"
UNIT = r"\s*(km|cm|mm|m|metres?|meters?|ft|feet|inch(?:es)?|units?|tiles?)?\b"
NOUN = r"(?:(?:big|large|small|smaller|larger|bigger|square|rectangular|new|old|wooden|green|red|blue)\s+)*([a-z]+)"
# 'a square stage ... has sides of 24 m', 'a square carpet with side 17 m', 'a square of side 9'
SQUARE = re.compile(
    r"\bsquare\s+"
    + NOUN
    + r"[^.?!]{0,60}?\bsides?(?:\s+length)?\s*(?:of|is|are|=|measuring|:)?\s*"
    + NUM
    + UNIT,
    re.I,
)
SQUARE_SIDE_FIRST = re.compile(
    r"\b" + NUM + UNIT + r"\s*(?:-|by\s*" + NUM + r"\s*\w*\s*)?square\s+" + NOUN, re.I
)
RECT = re.compile(
    r"\b(?:rectangular\s+|rectangle\s+)?"
    + NOUN
    + r"[^.?!]{0,40}?\b"
    + NUM
    + UNIT
    + r"\s*(?:by|x|×)\s*"
    + NUM
    + UNIT,
    re.I,
)
INNER_WORDS = re.compile(
    r"\b(middle|centre|center|inside|in the middle|placed on|laid on|on top)\b", re.I
)
CORNER_WORDS = re.compile(r"\b(corner|along one side|edge)\b", re.I)
LEFT_WORDS = re.compile(
    r"\b(not covered|uncovered|left|leftover|remaining|rest of|border|path|around|outside|free|empty|to paint|"
    r"to be (painted|tiled|covered)|still)\b",
    re.I,
)
STOP = {
    "at",
    "with",
    "has",
    "have",
    "is",
    "are",
    "of",
    "on",
    "in",
    "measuring",
    "measures",
    "that",
    "which",
    "whose",
    "was",
    "and",
    ",",
}


def _name(words: str) -> str:
    """'stage at the football stadium' → 'stage'; 'flower bed with' → 'flower bed'; 'garden is' → 'garden'."""
    out: list[str] = []
    for w in re.findall(r"[a-z]+|,", words.lower()):
        if w in STOP or w in SKIP_NOUNS:
            if out:
                break
            continue
        if w in ("a", "an", "the", "big", "large", "small", "rectangular", "square", "new", "old"):
            continue
        out.append(w)
        if len(out) == 2:
            break
    return " ".join(out)


SKIP_NOUNS = {
    "of",
    "with",
    "and",
    "the",
    "a",
    "an",
    "is",
    "has",
    "metres",
    "meters",
    "units",
    "root",
    "number",
    "numbers",
    "tiles",
}


def _f(x: str) -> float | int:
    v = float(x)
    return int(v) if v.is_integer() else v


def shapes_in(text: str) -> list[dict[str, Any]]:
    """Every square / rectangle the text gives a size for, in order: {'w', 'h', 'name', 'unit'}."""
    t = text.replace("×", " x ")
    out: list[tuple[int, dict[str, Any]]] = []
    for m in SQUARE.finditer(t):
        out.append(
            (
                m.start(),
                {
                    "w": _f(m.group(2)),
                    "h": _f(m.group(2)),
                    "name": _name(t[m.start() + 7 : m.start(2)]) or "square",
                    "unit": (m.group(3) or "").lower(),
                },
            )
        )
    for m in RECT.finditer(t):
        before = t[max(0, m.start(2) - 40) : m.start(2)]
        before = re.split(r"[.?!]", before)[-1]
        words = [
            w
            for w in re.findall(r"[a-z]+", before.lower())
            if w not in STOP
            and w not in SKIP_NOUNS
            and w
            not in (
                "a",
                "an",
                "the",
                "big",
                "large",
                "small",
                "rectangular",
                "rectangle",
                "new",
                "old",
                "wide",
                "long",
            )
        ]
        name = words[-1] if words else "rectangle"
        if any(abs(m.start() - s) < 8 for s, _ in out):
            continue
        out.append(
            (
                m.start(),
                {
                    "w": _f(m.group(2)),
                    "h": _f(m.group(4)),
                    "name": name,
                    "unit": (m.group(3) or m.group(5) or "").lower(),
                },
            )
        )
    out.sort(key=lambda x: x[0])
    seen, res = set(), []
    for _, s in out:
        key = (s["w"], s["h"], s["name"])
        if key not in seen and 0 < s["w"] <= 10000 and 0 < s["h"] <= 10000:
            seen.add(key)
            res.append(s)
    return res


def scene_of(story: str, question: str = "") -> dict[str, Any] | None:
    """A big shape with a smaller one in/on it, from the story. None when the story doesn't say enough to draw it right."""
    text = f"{story} {question}"
    sh = shapes_in(text)
    if len(sh) < 2:
        return None
    a, b = sh[0], sh[1]
    outer, inner = (a, b) if a["w"] * a["h"] >= b["w"] * b["h"] else (b, a)
    if inner["w"] > outer["w"] or inner["h"] > outer["h"]:
        if inner["h"] <= outer["w"] and inner["w"] <= outer["h"]:
            inner = {**inner, "w": inner["h"], "h": inner["w"]}
        else:
            return None  # the smaller one doesn't fit inside: don't draw it wrong
    unit = outer["unit"] or inner["unit"]
    unit = {
        "metres": "m",
        "metre": "m",
        "meters": "m",
        "meter": "m",
        "feet": "ft",
        "units": "",
        "unit": "",
        "tiles": "",
        "tile": "",
    }.get(unit, unit)
    place = "corner" if CORNER_WORDS.search(text) and not INNER_WORDS.search(text) else "middle"
    return {
        "concept": "area_scene",
        "outer": [outer["w"], outer["h"]],
        "inner": [inner["w"], inner["h"]],
        "outer_name": outer["name"],
        "inner_name": inner["name"],
        "unit": unit,
        "place": place,
        "shade": "inner"
        if question
        and inner["name"].split()[0] in question.lower()
        and not LEFT_WORDS.search(question)
        else "outer",
    }


def from_gpt(v: dict[str, Any]) -> dict[str, Any] | None:
    """GPT's {"kind": "area", "outer": [w, h], "inner": [w, h], ...} → the same picture, checked (inner must fit)."""
    try:
        ow, oh = (float(x) for x in v["outer"])
        iw, ih = (float(x) for x in v["inner"])
    except Exception:  # noqa: BLE001
        return None
    if not (0 < iw <= ow <= 10000 and 0 < ih <= oh <= 10000):
        return None

    def clean(x: float) -> float | int:
        return int(x) if float(x).is_integer() else x

    return {
        "concept": "area_scene",
        "outer": [clean(ow), clean(oh)],
        "inner": [clean(iw), clean(ih)],
        "outer_name": str(v.get("outer_name") or "big shape")[:20],
        "inner_name": str(v.get("inner_name") or "small shape")[:20],
        "unit": str(v.get("unit") or "")[:6],
        "place": "corner" if v.get("place") == "corner" else "middle",
        "shade": "inner" if v.get("shade") == "inner" else "outer",
    }
