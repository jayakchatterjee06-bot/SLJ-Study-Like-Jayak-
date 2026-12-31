"""Loads the curriculum files (fixed, written by teachers) and parses answers.

Ported from Quest Companion v68.3 (backend/app/content.py).
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from app.features.engine.yaml_io import CONTENT_DIR, load


@lru_cache
def pack(subject: str = "math") -> dict[str, Any]:
    data: dict[str, Any] = load(CONTENT_DIR / subject / "pack.yaml")
    return data


def class_info(grade: int, board: str = "CBSE") -> dict[str, Any]:
    classes = pack()["classes"]
    g = grade if grade in classes else min(classes, key=lambda k: abs(k - grade))
    c = dict(classes[g])
    refs = c.pop("refs")
    # State boards and others largely follow NCERT, so they get the CBSE/NCERT reference.
    c["refs"] = refs.get(board, refs["CBSE"]) if isinstance(refs, dict) else refs
    c["all_refs"] = refs
    return {"grade": g, **c}


_EXTRA: dict[str, dict[str, list[Any]]] = {}


def _extra_templates(subject: str) -> dict[str, list[Any]]:
    if subject not in _EXTRA:
        f = CONTENT_DIR / subject / "extra_templates.yaml"
        try:
            _EXTRA[subject] = (load(f) or {}) if f.exists() else {}
        except Exception:  # noqa: BLE001  (bad extra content never stops a lesson)
            _EXTRA[subject] = {}
    return _EXTRA[subject]


@lru_cache
def concept(cid: str, subject: str = "math") -> dict[str, Any]:
    """A concept's teacher-written content. A question SHAPE (e.g. sq_count) names its topic as 'parent' and
    inherits what it doesn't write itself (the topic's definition, rule, video rules, pictures...)."""
    d: dict[str, Any] = load(CONTENT_DIR / subject / "concepts" / f"{cid}.yaml")
    extra = _extra_templates(subject).get(cid)
    if extra and isinstance(
        d.get("templates"), list
    ):  # more situations, same maths (content/math/extra_templates.yaml)
        d = {**d, "templates": d["templates"] + [t for t in extra if t not in d["templates"]]}
    if d.get("parent"):
        base = concept(d["parent"], subject)
        out = {**base, **d}
        for k in ("explain", "textbook"):
            if isinstance(base.get(k), dict):
                out[k] = {**base[k], **(d.get(k) or {})}
        out["topic_title"] = base["title"]
        return out
    return d


@lru_cache
def stories() -> dict[str, Any]:
    data: dict[str, Any] = load(CONTENT_DIR / "stories.yaml")
    return data


NUM_WORDS = {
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
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
}


def numbers_in(text: str) -> list[int]:
    """All integers in text, understanding −5, -5, 'minus 5' and 'negative 5'."""
    t = text.replace("−", "-").replace("–", "-")
    t = re.sub(r"\b(minus|negative)\s+(\d+)", r"-\2", t, flags=re.I)
    t = re.sub(
        r"\b(minus|negative)\s+([a-z]+)",
        lambda m: f"-{NUM_WORDS.get(m.group(2).lower(), m.group(2))}",
        t,
        flags=re.I,
    )
    out = [int(n) for n in re.findall(r"(?<![\w.])-?\d+", t)]
    if not out:
        out = [NUM_WORDS[w] for w in re.findall(r"[a-z]+", t.lower()) if w in NUM_WORDS]
    return out


def parse_answer(text: str, kind: str) -> int | tuple[int, int] | None:
    nums = numbers_in(text)
    if kind == "number":
        return nums[0] if nums else None
    return (nums[0], nums[1]) if len(nums) >= 2 else None
