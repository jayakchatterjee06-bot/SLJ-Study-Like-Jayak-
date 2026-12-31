"""Question formats: ONE place that knows every style of question the app can ask.

Every format has the same three jobs:
    make(cid, rng)   -> an item (or None if this format doesn't suit this kind of question)
    public(item)     -> what the screen may see (never the answer)
    mark(item, ans)  -> {"ok", "why", "tip", "answer", ...}

Lessons, the level quiz, the chapter test and the Idea lab all use these, and the frontend shows every one of them
with ONE component (components/QuestionCard.tsx). To add a new style: write make_<style> and mark_<style>, add it to
FORMATS, and add how it looks to QuestionCard. Nothing else changes.

Rules every format keeps (tests/test_formats.py checks them over every kind):
  • every number is worked out by the engine (SPECS, content steps, safe arithmetic), never typed by hand here;
  • the answer never leaves the server before the child answers (keys starting with "_" are private);
  • every item has a reason ("_why") that is shown after marking, right or wrong.

Item (internal):
    {"id", "format", "idea": cid, "tag": short label, "prompt": markdown, "ask": optional second line,
     "options" | "items" | "left"/"right" | "lines" | "line": the format's own payload,
     "picture": optional widget,  "_answer": ..., "_why": str, "_tips": {given -> tip}}

Ported from Quest Companion v68.3 (backend/app/formats.py).
"""

from __future__ import annotations

import math
import random
import re
import uuid
from collections.abc import Callable
from typing import Any

from app.features.engine import bank, content, practice
from app.features.engine.concepts import SPECS, all_facts, show
from app.features.engine.generator import fill

LABEL = {
    "number": "✏️ Type the answer",
    "choice": "🔘 Pick one",
    "asn": "🤔 Always, sometimes or never?",
    "tf": "🤔 True or false?",
    "order": "↕️ Put in order",
    "match": "🔗 Match the pairs",
    "odd": "🧩 Odd one out",
    "fill": "🧱 Fill the missing step",
    "place": "📏 Place it on the number line",
}

MINUS = "−"


def m(v: Any) -> str:
    """A number as the child reads it (real minus sign, no .0)."""
    return (
        show(v).replace("-", MINUS) if isinstance(v, (int, float)) else str(v).replace("-", MINUS)
    )


def _norm(t: Any) -> str:
    return re.sub(r"[\s*$]", "", str(t)).replace("−", "-").replace("–", "-").lower()


def _new(fmt: str, cid: str, prompt: str, **kw: Any) -> dict[str, Any]:
    return {
        "id": uuid.uuid4().hex[:10],
        "format": fmt,
        "idea": cid,
        "tag": kw.pop("tag", None) or _title(cid),
        "prompt": prompt,
        **kw,
    }


def _title(cid: str) -> str:
    try:
        title: str = content.concept(cid)["title"]
        return title
    except Exception:  # noqa: BLE001  (an idea that isn't a lesson kind)
        return cid


def chapter(cid: str) -> str:
    return (
        "int"
        if cid.startswith("int_")
        else "sq"
        if cid.startswith("sq_")
        else "co"
        if cid.startswith("co_")
        else "other"
    )


# =============================================================== the formats


# ---- type the answer / pick one: the lesson kinds themselves (numbers and wrong options come from SPECS) ----
def make_number(cid: str, rng: random.Random, level: str = "medium") -> dict[str, Any] | None:
    if cid not in SPECS or SPECS[cid].kind != "number" or cid not in practice.Q:
        return None
    q = practice.question(cid, level, rng, kind="number")
    if q["type"] != "number":
        return None
    return _new(
        "number",
        cid,
        q["prompt"],
        _answer=q["answer"],
        _why=q["why"],
        _tips=dict(q.get("tips") or {}),
    )


def make_choice(cid: str, rng: random.Random, level: str = "medium") -> dict[str, Any] | None:
    if cid not in SPECS or cid not in practice.Q:
        return None
    q = practice.question(cid, level, rng, kind="mcq")
    if q["type"] != "mcq" or len(q["options"]) < 3:
        return None
    opts = list(q["options"])
    return _new(
        "choice",
        cid,
        q["prompt"],
        options=opts,
        _answer=opts[q["answer"]],
        _why=q["why"],
        _tips={opts[int(i)]: t for i, t in (q.get("tips") or {}).items()},
    )


def make_idea_check(cid: str, rng: random.Random, level: str = "medium") -> dict[str, Any] | None:
    """The topic's researched check-your-understanding question (content explain.check)."""
    try:
        ch = content.concept(cid).get("explain", {}).get("check")
    except Exception:  # noqa: BLE001
        ch = None
    if not ch:
        return None
    opts = list(ch["options"])
    return _new(
        "choice",
        cid,
        ch["q"],
        options=opts,
        _answer=opts[ch["correct"]],
        _why=ch["why"],
        tag="Idea check",
    )


# ---- always / sometimes / never, true / false: hand-checked claims (bank.py re-checks every claim at load) ----
def make_asn(cid: str, rng: random.Random, level: str = "medium") -> dict[str, Any] | None:
    pool = [x for x in bank.BANK if x["idea"] == cid] or [
        x for x in bank.BANK if chapter(x["idea"]) == chapter(cid)
    ]
    if not pool:
        return None
    it = rng.choice(pool)
    fmt = "asn" if it["kind"] == "asn" else "tf"
    opts = list(bank.ASN if fmt == "asn" else bank.TF)
    return _new(
        fmt,
        it["idea"],
        f"**{it['claim']}**",
        options=opts,
        ask="Is it always true, sometimes true, or never true?"
        if fmt == "asn"
        else "True or false?",
        picture_after=it.get("pic"),
        _answer=it["answer"],
        _why=it["why"],
    )


# ---- put in order ----
def _order_values(ch: str, rng: random.Random) -> tuple[str, list[tuple[str, float]], str] | None:
    if ch == "int":
        vals = rng.sample([v for v in range(-15, 16) if v != 0], 3) + [
            rng.choice([0, rng.randint(-15, 15)])
        ]
        if len(set(vals)) < 4 or sum(v < 0 for v in vals) < 2:
            vals = [rng.randint(-15, -9), rng.randint(-8, -1), 0, rng.randint(1, 15)]
        return (
            "Put these in order, **smallest first**.",
            [(m(v), float(v)) for v in vals],
            "smallest first",
        )
    if ch == "sq":
        cands: list[tuple[str, float]] = []
        while len(cands) < 4:
            k = rng.choice(["sq", "root", "rough", "plain"])
            if k == "sq":
                n = rng.randint(2, 9)
                t, v = f"{n}²", float(n * n)
            elif k == "root":
                n = rng.randint(2, 12)
                t, v = f"√{n * n}", float(n)
            elif k == "rough":
                n = rng.randint(5, 120)
                if math.isqrt(n) ** 2 == n:
                    continue
                t, v = f"√{n}", math.sqrt(n)
            else:
                v = float(rng.randint(2, 60))
                t = m(int(v))
            if all(abs(v - w) >= 0.4 for _, w in cands) and all(t != s for s, _ in cands):
                cands.append((t, v))
        return "Put these in order, **smallest first**.", cands, "smallest first"
    if ch == "co":
        ds = rng.sample(range(1, 10), 4)
        pts: list[tuple[str, float]] = []
        for d in ds:
            x, y = rng.choice([(d, 0), (-d, 0), (0, d), (0, -d)])
            pts.append((f"({m(x)}, {m(y)})", float(d)))
        return (
            "Put these points in order of **distance from the origin**, nearest first.",
            pts,
            "nearest first",
        )
    return None


def make_order(cid: str, rng: random.Random, level: str = "medium") -> dict[str, Any] | None:
    got = _order_values(chapter(cid), rng)
    if not got:
        return None
    prompt, vals, how = got
    right = [t for t, _ in sorted(vals, key=lambda tv: tv[1])]
    items = [t for t, _ in vals]
    while items == right:
        rng.shuffle(items)

    def fmtv(v: float) -> str:
        return m(int(v)) if float(v).is_integer() else f"≈ {v:.2f}"

    why = " < ".join(
        f"{t}" + ("" if t == fmtv(v) else f" ({fmtv(v)})")
        for t, v in sorted(vals, key=lambda tv: tv[1])
    )
    return _new(
        "order",
        cid,
        prompt,
        items=items,
        ask=f"Tap them in order: {how}.",
        _answer=right,
        _why=why,
        tag="Order",
    )


# ---- match the pairs ----
def make_match(cid: str, rng: random.Random, level: str = "medium") -> dict[str, Any] | None:
    ch = chapter(cid)
    pairs: list[tuple[str, str]] = []
    if ch == "sq":
        for n in rng.sample(range(2, 16), 4):
            pairs.append((f"{n}²", m(n * n)))
        prompt, why = "Match each square to its value.", ", ".join(f"{a} = {b}" for a, b in pairs)
    elif ch == "int":
        used: set[int] = set()
        while len(pairs) < 4:
            a, b = rng.randint(-9, 9), rng.randint(-9, 9)
            op = rng.choice(["+", "−", "×"])
            v = a + b if op == "+" else a - b if op == "−" else a * b
            if v in used or a == 0 or b == 0:
                continue
            used.add(v)
            pairs.append((f"{m(a)} {op} {'(' + m(b) + ')' if b < 0 else m(b)}", m(v)))
        prompt, why = "Match each sum to its answer.", "; ".join(f"{a} = {b}" for a, b in pairs)
    elif ch == "co":
        names = {
            (1, 1): "Quadrant I",
            (-1, 1): "Quadrant II",
            (-1, -1): "Quadrant III",
            (1, -1): "Quadrant IV",
        }
        for (sx, sy), q in names.items():
            pairs.append((f"({m(sx * rng.randint(1, 8))}, {m(sy * rng.randint(1, 8))})", q))
        rng.shuffle(pairs)
        prompt, why = (
            "Match each point to its quadrant.",
            "Signs (+, +) → I, (−, +) → II, (−, −) → III, (+, −) → IV.",
        )
    else:
        return None
    left = [a for a, _ in pairs]
    right = [b for _, b in pairs]
    rng.shuffle(right)
    return _new(
        "match",
        cid,
        prompt,
        left=left,
        right=right,
        ask="Tap one on the left, then its partner on the right.",
        _answer={a: b for a, b in pairs},
        _why=why,
        tag="Match",
    )


# ---- odd one out ----
def make_odd(cid: str, rng: random.Random, level: str = "medium") -> dict[str, Any] | None:
    ch = chapter(cid)
    if ch == "sq":
        sq = [n * n for n in rng.sample(range(4, 16), 3)]
        r = rng.randint(5, 14)
        odd_n = r * r + rng.choice([-2, -1, 1, 2, 3])
        opts = [m(v) for v in sq] + [m(odd_n)]
        why = (
            f"{', '.join(f'{m(v)} = {math.isqrt(v)}²' for v in sq)}. But **{m(odd_n)}** sits between {math.isqrt(odd_n)}² = "
            f"{math.isqrt(odd_n) ** 2} and {math.isqrt(odd_n) + 1}² = {(math.isqrt(odd_n) + 1) ** 2}, so it is not a perfect square."
        )
        prompt, answer = "Which one is **not** a perfect square?", m(odd_n)
    elif ch == "int":
        neg: list[str] = []
        while len(neg) < 3:
            a, b = rng.randint(2, 9), rng.randint(2, 9)
            e = rng.choice([f"({MINUS}{a}) × {b}", f"{a} × ({MINUS}{b})"])
            if e not in neg:
                neg.append(e)
        a, b = rng.randint(2, 9), rng.randint(2, 9)
        odd = f"({MINUS}{a}) × ({MINUS}{b})"
        opts, answer = neg + [odd], odd
        prompt = "Three of these products are negative. Which one is **not**?"
        why = f"One negative sign makes a product negative. **{odd} = {a * b}**: two negatives make a positive."
    elif ch == "co":
        sx, sy = rng.choice([(1, 1), (-1, 1), (-1, -1), (1, -1)])
        pts: list[str] = []
        while len(pts) < 3:
            p = f"({m(sx * rng.randint(1, 8))}, {m(sy * rng.randint(1, 8))})"
            if p not in pts:
                pts.append(p)
        ox, oy = rng.choice([s for s in [(1, 1), (-1, 1), (-1, -1), (1, -1)] if s != (sx, sy)])
        odd = f"({m(ox * rng.randint(1, 8))}, {m(oy * rng.randint(1, 8))})"
        q = {(1, 1): "I", (-1, 1): "II", (-1, -1): "III", (1, -1): "IV"}
        opts, answer = pts + [odd], odd
        prompt = "Which point is in a **different quadrant** from the others?"
        why = f"The other three are in quadrant {q[(sx, sy)]}; **{odd}** is in quadrant {q[(ox, oy)]} (look at the signs)."
    else:
        return None
    rng.shuffle(opts)
    return _new("odd", cid, prompt, options=opts, _answer=answer, _why=why, tag="Odd one out")


# ---- fill the missing step: the teacher-written worked steps of a kind, with ONE number blanked out ----
BOLD_NUM = re.compile(r"\*\*([−-]?\d+)\*\*")


def _hidden(i: int, mm: re.Match[str], q: str, given: set[int], lines: list[str]) -> bool:
    """The blanked number must be WORKED OUT: not in the question, and not written anywhere else on the page."""
    v = mm.group(1).replace("−", "-").lstrip("-")
    if int(v) in given:
        return False
    rest = q + " " + " ".join(ln for j, ln in enumerate(lines) if j != i)
    return not re.search(rf"(?<![\d.]){re.escape(v)}(?![\d.])", rest.replace("−", "-"))


def make_fill(cid: str, rng: random.Random, level: str = "medium") -> dict[str, Any] | None:
    if cid not in SPECS or SPECS[cid].kind != "number" or cid not in practice.Q:
        return None
    c = content.concept(cid)
    steps = c.get("steps") or []
    if len(steps) < 2:
        return None
    for _ in range(6):
        p = SPECS[cid].pick(2, rng)
        f = dict(all_facts(cid, p))
        try:
            lines = [fill(s, f) for s in steps]
        except Exception:  # noqa: BLE001  (a step needs a fact this pick lacks)
            continue
        q = fill(practice.Q[cid], practice._facts(cid, p))
        given = {int(x) for x in re.findall(r"\d+", q)}
        spots = [(i, mm) for i, ln in enumerate(lines) for mm in BOLD_NUM.finditer(ln)]
        worked = [(i, mm) for i, mm in spots if _hidden(i, mm, q, given, lines)]
        if not worked:
            continue
        middle = [
            w for w in worked if w[0] < len(lines) - 1
        ]  # a gap in the middle of the working if there is one
        i, mm = rng.choice(middle or worked)
        val = int(mm.group(1).replace("−", "-"))
        raw = mm.group(1)
        line = lines[i][: mm.start()] + "**___**" + lines[i][mm.end() :]
        line = re.sub(
            rf"(?<![\d.]){re.escape(raw.lstrip('-−'))}(?![\d.])", "___", line
        )  # every copy of it on that line too
        shown = [
            re.sub(r"(?<![\w$^])-(?=\d)", MINUS, x) for x in lines[:i] + [line] + lines[i + 1 :]
        ]  # real minus signs
        return _new(
            "fill",
            cid,
            q,
            lines=shown,
            blank=i,
            ask=f"What number goes in the gap on line {i + 1}?",
            _answer=val,
            _why=" → ".join(re.sub(r"\*\*", "", x) for x in lines),
            tag="Missing step",
        )
    return None


# ---- place it on the number line ----
def make_place(cid: str, rng: random.Random, level: str = "medium") -> dict[str, Any] | None:
    ch = chapter(cid)
    v: float  # a root (sq) or a whole number (int): the value itself is never converted
    if ch == "sq":
        while True:
            n = rng.randint(5, 150)
            if math.isqrt(n) ** 2 != n:
                break
        lo = math.isqrt(n)
        v = math.sqrt(n)
        return _new(
            "place",
            cid,
            f"Where does **√{n}** go on the number line?",
            line={"min": lo - 1, "max": lo + 2, "step": 0.1},
            ask="Drag the marker, then press Check.",
            _answer=round(v, 2),
            _tol=0.15,
            _why=f"{lo}² = {lo * lo} and {lo + 1}² = {(lo + 1) ** 2}, so √{n} is between {lo} and {lo + 1}, about **{v:.2f}**.",
            tag="Number line",
        )
    if ch == "int":
        a, b = rng.randint(-9, 9), rng.randint(1, 9)
        op = rng.choice(["+", "−"])
        v = a + b if op == "+" else a - b
        if not -12 <= v <= 12 or a == 0:
            a, b, op, v = -3, 5, "+", 2
        return _new(
            "place",
            cid,
            f"Work out **{m(a)} {op} {b}** and put the answer on the number line.",
            line={"min": -12, "max": 12, "step": 1},
            ask="Drag the marker, then press Check.",
            _answer=v,
            _tol=0,
            _why=f"Start at {m(a)} and move {b} to the {'right' if op == '+' else 'left'}: you land on **{m(v)}**.",
            tag="Number line",
        )
    return None


FORMATS: dict[str, Callable[..., dict[str, Any] | None]] = {
    "number": make_number,
    "choice": make_choice,
    "asn": make_asn,
    "order": make_order,
    "match": make_match,
    "odd": make_odd,
    "fill": make_fill,
    "place": make_place,
}
VARIETY = [
    "asn",
    "order",
    "match",
    "odd",
    "fill",
    "place",
]  # the "not just a number" styles, rotated through quizzes


def make(fmt: str, cid: str, rng: random.Random, level: str = "medium") -> dict[str, Any] | None:
    """One item of this format about this kind, or None if it doesn't suit it."""
    try:
        return FORMATS[fmt](cid, rng, level)
    except Exception:  # noqa: BLE001  (a format must never break a lesson)
        return None


def mix(
    cids: list[str],
    n: int,
    rng: random.Random,
    level: str = "medium",
    first_idea_check: bool = True,
    variety_every: int = 2,
) -> list[dict[str, Any]]:
    """n items about these kinds, in different formats: (an idea check), then every `variety_every`-th item in a
    'not just a number' style, the rest numbers questions. Never the same prompt twice."""
    out: list[dict[str, Any]] = []
    if first_idea_check and cids:
        it = make_idea_check(cids[0], rng)
        if it:
            out.append(it)
    styles = VARIETY[:]
    rng.shuffle(styles)
    k = tries = 0
    while len(out) < n and tries < n * 12:
        tries += 1
        cid = cids[
            (len(out) + tries // 4) % len(cids)
        ]  # rotate through the kinds (a few tries per kind)
        fmt = (
            styles[k % len(styles)]
            if (len(out) % variety_every == 1 or len(cids) == 0)
            else rng.choice(["choice", "choice", "number"])
        )
        it = make(fmt, cid, rng, level)
        if fmt in VARIETY and it is None:
            k += 1
            continue
        if it and all(
            _norm(it["prompt"]) != _norm(o["prompt"])
            or it["format"] in ("order", "match", "odd", "place")
            for o in out
        ):
            it["asked_for"] = cid  # the kind this item stands for (for 'revise what you missed')
            out.append(it)
            if fmt in VARIETY:
                k += 1
    return out[:n]


# =============================================================== showing and marking


def public(item: dict[str, Any]) -> dict[str, Any]:
    """What the screen gets: never the answer, the tips or the reason."""
    out = {k: v for k, v in item.items() if not k.startswith("_") and k != "picture_after"}
    out["label"] = LABEL.get(item["format"], "")
    return out


def answer_text(item: dict[str, Any]) -> str:
    a = item["_answer"]
    if item["format"] == "order":
        return ", ".join(a)
    if item["format"] == "match":
        return "; ".join(f"{k} → {v}" for k, v in a.items())
    if item["format"] == "place":
        return m(a) if float(a).is_integer() else f"about {a:.2f}"
    return m(a)


def mark(item: dict[str, Any], given: Any) -> dict[str, Any]:
    """Mark one answer. Returns ok (right or not), why (always), tip (for a known mistake), answer (shown after),
    and for order/match how many parts were right. 'error' means it wasn't a usable answer (nothing is counted)."""
    fmt = item["format"]
    why = item.get("_why", "")
    out: dict[str, Any] = {"why": why, "answer": answer_text(item)}
    if item.get("picture_after"):
        out["picture"] = item["picture_after"]
    if fmt in ("choice", "asn", "tf", "odd"):
        opts = item.get("options") or []
        g = next((o for o in opts if _norm(o) == _norm(given)), None)
        if g is None and str(given).isdigit() and int(given) < len(opts):
            g = opts[int(given)]  # an option's index is fine too
        if g is None:
            return {"error": "pick one of the options"}
        ok = _norm(g) == _norm(item["_answer"])
        return {**out, "ok": ok, "tip": "" if ok else (item.get("_tips") or {}).get(g, "")}
    if fmt in ("number", "fill"):
        v: Any = content.parse_answer(
            "" if given is None else str(given), "number"
        )  # (0 is a real answer)
        if v is None:
            return {"error": "type a number"}
        ok = v == item["_answer"]
        return {**out, "ok": ok, "tip": "" if ok else (item.get("_tips") or {}).get(str(v), "")}
    if fmt == "place":
        try:
            v = float(str(given).replace("−", "-"))
        except (TypeError, ValueError):
            return {"error": "place the marker"}
        ok = abs(v - float(item["_answer"])) <= float(item.get("_tol", 0)) + 1e-9
        return {
            **out,
            "ok": ok,
            "tip": ""
            if ok
            else ("A bit too far right." if v > item["_answer"] else "A bit too far left."),
        }
    if fmt == "order":
        got: Any = given if isinstance(given, list) else [x for x in str(given).split("|") if x]
        right = item["_answer"]
        if sorted(_norm(x) for x in got) != sorted(_norm(x) for x in right):
            return {"error": "put every one in order"}
        n_ok = sum(_norm(a) == _norm(b) for a, b in zip(got, right, strict=False))
        return {
            **out,
            "ok": n_ok == len(right),
            "parts": [n_ok, len(right)],
            "correct": right,
            "tip": "" if n_ok == len(right) else f"{n_ok} of {len(right)} are in the right place.",
        }
    if fmt == "match":
        got = given if isinstance(given, dict) else {}
        right = item["_answer"]
        if set(got) != set(right):
            return {"error": "match every one"}
        n_ok = sum(_norm(got[k]) == _norm(v) for k, v in right.items())
        return {
            **out,
            "ok": n_ok == len(right),
            "parts": [n_ok, len(right)],
            "correct": right,
            "tip": "" if n_ok == len(right) else f"{n_ok} of {len(right)} pairs are right.",
        }
    return {"error": "unknown question"}


class Store:
    """Per-session store of standalone items (Idea lab, practice cards); answers never leave the server until marked."""

    def __init__(self) -> None:
        self.items: dict[str, dict[str, Any]] = {}

    def put(self, item: dict[str, Any]) -> dict[str, Any]:
        self.items[item["id"]] = item
        while len(self.items) > 60:
            self.items.pop(next(iter(self.items)))
        return public(item)

    def mark(self, item_id: str, given: Any) -> dict[str, Any]:
        it = self.items.get(item_id)
        if not it:
            return {"error": "that question has expired: ask for a new one"}
        res = mark(it, given)
        if "error" in res:
            return res
        it["_tries"] = it.get("_tries", 0) + 1
        if not res["ok"] and it["_tries"] < 2:
            # a second chance before the answer is shown (the same rule as lessons: reconsider first)
            return {
                "ok": False,
                "retry": True,
                "tip": res.get("tip") or "Not quite. Have another go!",
                **({"parts": res["parts"]} if "parts" in res else {}),
            }
        self.items.pop(item_id, None)  # done: the answer and the reason are now shown
        return res
