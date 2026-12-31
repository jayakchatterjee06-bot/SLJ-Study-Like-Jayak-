"""v68: scenes. GPT describes a picture in a small drawing language; the engine checks it and our player draws it.

A scene = {"title": str, "steps": [{"caption": str, "add": [item, ...], "clear": bool?}]}
Each step ADDS its items to what is already drawn (unless "clear": true). Coordinates are in UNITS (one tile = 1 unit).

Items (anything else is dropped):
  tiles      {"type":"tiles", "x":0, "y":0, "w":3, "h":3, "color":"a"|"b"|"c"|"d"|"plain", "label":"3²"}   a block of unit tiles
  rect       {"type":"rect",  "x", "y", "w", "h", "color", "label"}                 a solid area (for big sizes), drawn to scale
  tri        {"type":"tri",   "points":[[x,y],[x,y],[x,y]], "color"}
  arrow      {"type":"arrow", "from":[x,y], "to":[x,y], "label"?}
  label      {"type":"label", "x", "y", "text", "size":"s"|"m"|"l"}
  numberline {"type":"numberline", "from":-10, "to":10, "marks":[ints], "hops":[[a,b], ...]}   drawn along y = 0 of its own row
  dot        {"type":"dot",   "x", "y", "label"?}

The checker: keeps only known items with sane numbers; recomputes every 'expression = number' in captions and labels and
corrects wrong results; hides the child's own answer when it isn't earned yet; caps sizes (≤ 8 steps, ≤ 900 tiles a step).

Ported from Quest Companion v68.3 (backend/app/scenes.py).
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from app.features.engine.audit import safe_eval
from app.features.engine.quick_answers import hide_secret

COLORS = {"a", "b", "c", "d", "plain"}
MAX_STEPS, MAX_TILES, MAX_UNITS = 8, 900, 60

LANGUAGE = """{"kind": "scene", "scene": {"title": "...", "steps": [{"caption": "one sentence, maths like 1 + 4 = 5", "add": [items]}]}}
   A SCENE: your own step-by-step picture, drawn by the app and checked by the engine. Each step ADDS items (or "clear": true
   to start fresh). Units: one tile = 1. Items:
     {"type":"tiles","x":0,"y":0,"w":3,"h":3,"color":"a"|"b"|"c"|"d","label":"3² = 9"}   (unit tiles, w and h <= 20)
     {"type":"rect","x":0,"y":0,"w":30,"h":12,"color":"b","label":"30 × 12"}   (a solid area for big sizes)
     {"type":"tri","points":[[0,0],[4,0],[0,3]],"color":"c"}
     {"type":"arrow","from":[0,5],"to":[6,5],"label":"slide"}
     {"type":"label","x":3,"y":-1,"text":"1 + 3 + 5 = 9","size":"m"}
     {"type":"numberline","from":-5,"to":10,"marks":[1,4,9],"hops":[[1,4]]}   (only for integers / number line topics)
     {"type":"dot","x":2,"y":3,"label":"(2, 3)"}
   Lay things out left to right with a gap of 1 between pictures; captions say what the new items show, with real numbers.
   PREFER a scene for explaining an idea (it can show anything: growing squares, cutting and sliding, counting)."""

_NUM = r"-?\d+(?:\.\d+)?"


def _num(v: Any, lo: float, hi: float) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if lo <= x <= hi and x == x else None


def _text(v: Any, n: int = 80) -> str:
    return re.sub(r"[<>{}]", "", str(v or ""))[:n]


def _check_maths(text: str, notes: list[str]) -> str:
    """Every 'a op b op c = r' in the text is recomputed; a wrong r is replaced by the true value."""

    def fix(m: re.Match[str]) -> str:
        expr, shown = m.group(1), m.group(2)
        e = expr.strip().replace("²", "**2").replace("³", "**3")
        got = safe_eval(e)
        if got is None:
            return m.group(0)
        try:
            ok = abs(Decimal(shown) - got) <= Decimal("0.000001") * max(Decimal(1), abs(got))
        except Exception:  # noqa: BLE001
            return m.group(0)
        if ok:
            return m.group(0)
        true = str(got.normalize()) if got != got.to_integral() else str(int(got))
        notes.append(f"Scene maths corrected: {expr.strip()} = {shown} → {true}")
        return f"{expr}= {true}"

    text = text.replace("⁄", "/").replace("∕", "/")  # v68.2: '3 ÷ 4 = 3⁄4' is right, not '= 3'
    pat = re.compile(
        r"((?:\(?\s*"
        + _NUM
        + r"\s*\)?[²³]?\s*[-+×x*÷/−]\s*)+\(?\s*"
        + _NUM
        + r"\s*\)?[²³]?\s*)=\s*("
        + _NUM
        + r")(?!\d|\.\d|\s*[/÷]\s*\d)"
    )
    text = pat.sub(fix, text)

    def power(m: re.Match[str]) -> str:  # '7² = 48' alone (no + − × ÷)
        b, e, shown = int(m.group(1)), 2 if m.group(2) == "²" else 3, m.group(3)
        if str(b**e) == shown:
            return m.group(0)
        notes.append(f"Scene maths corrected: {b}{m.group(2)} = {shown} → {b**e}")
        return f"{b}{m.group(2)} = {b**e}"

    return re.sub(
        r"(?<![\d.+\-×*÷/−] )(?<![\d.])(\d+)\s*([²³])\s*=\s*(\d+)(?!\d|\.\d)", power, text
    )


def _item(it: dict[str, Any]) -> dict[str, Any] | None:
    t = it.get("type")
    col = it.get("color") if it.get("color") in COLORS else "a"
    if t in ("tiles", "rect"):
        x, y = (
            _num(it.get("x", 0), -MAX_UNITS, MAX_UNITS),
            _num(it.get("y", 0), -MAX_UNITS, MAX_UNITS),
        )
        cap = 20 if t == "tiles" else MAX_UNITS
        w, h = _num(it.get("w"), 0.5, cap), _num(it.get("h"), 0.5, cap)
        if x is None or y is None or w is None or h is None:
            return None
        if t == "tiles":
            w, h = round(w), round(h)
        return {
            "type": t,
            "x": x,
            "y": y,
            "w": w,
            "h": h,
            "color": col,
            "label": _text(it.get("label"), 40),
        }
    if t == "tri":
        pts = it.get("points")
        if not (isinstance(pts, list) and len(pts) == 3):
            return None
        ps = [
            [_num(p[0], -MAX_UNITS, MAX_UNITS), _num(p[1], -MAX_UNITS, MAX_UNITS)]
            for p in pts
            if isinstance(p, (list, tuple)) and len(p) == 2
        ]
        if len(ps) != 3 or any(None in p for p in ps):
            return None
        return {"type": "tri", "points": ps, "color": col}
    if t == "arrow":
        a: Any
        b: Any
        a, b = it.get("from"), it.get("to")
        try:
            f = [_num(a[0], -MAX_UNITS, MAX_UNITS), _num(a[1], -MAX_UNITS, MAX_UNITS)]
            g = [_num(b[0], -MAX_UNITS, MAX_UNITS), _num(b[1], -MAX_UNITS, MAX_UNITS)]
        except (TypeError, IndexError, KeyError):
            return None
        if None in f + g:
            return None
        return {"type": "arrow", "from": f, "to": g, "label": _text(it.get("label"), 30)}
    if t == "label":
        x, y = (
            _num(it.get("x", 0), -MAX_UNITS, MAX_UNITS),
            _num(it.get("y", 0), -MAX_UNITS, MAX_UNITS),
        )
        if None in (x, y) or not str(it.get("text") or "").strip():
            return None
        return {
            "type": "label",
            "x": x,
            "y": y,
            "text": _text(it.get("text"), 60),
            "size": it.get("size") if it.get("size") in ("s", "m", "l") else "m",
        }
    if t == "numberline":
        lo, hi = _num(it.get("from"), -100, 100), _num(it.get("to"), -100, 100)
        if lo is None or hi is None or not 2 <= hi - lo <= 40:
            return None
        marks = [
            int(m) for m in (it.get("marks") or []) if isinstance(m, (int, float)) and lo <= m <= hi
        ][:20]
        hops = [
            [int(h[0]), int(h[1])]
            for h in (it.get("hops") or [])
            if isinstance(h, (list, tuple))
            and len(h) == 2
            and all(isinstance(v, (int, float)) and lo <= v <= hi for v in h)
        ][:12]
        return {
            "type": "numberline",
            "from": int(lo),
            "to": int(hi),
            "marks": marks,
            "hops": hops,
            "y": _num(it.get("y", 0), -MAX_UNITS, MAX_UNITS) or 0,
        }
    if t == "dot":
        x, y = _num(it.get("x"), -MAX_UNITS, MAX_UNITS), _num(it.get("y"), -MAX_UNITS, MAX_UNITS)
        if None in (x, y):
            return None
        return {"type": "dot", "x": x, "y": y, "label": _text(it.get("label"), 20)}
    return None


def check(
    scene: Any, secret: str | None = None, grade: int = 8
) -> tuple[dict[str, Any] | None, list[str]]:
    """The engine's check of a GPT scene: (clean scene or None, notes for the run log)."""
    notes: list[str] = []
    if not isinstance(scene, dict) or not isinstance(scene.get("steps"), list):
        return None, ["Scene refused: no steps"]
    steps: list[dict[str, Any]] = []
    dropped = 0
    for st in scene["steps"][:MAX_STEPS]:
        if not isinstance(st, dict):
            continue
        items = []
        for it in (st.get("add") or [])[:60]:
            ok = _item(it) if isinstance(it, dict) else None
            if ok and ok["type"] == "numberline" and grade == 8:
                ok = None  # no number lines in the squares chapter
            if ok:
                for k in ("label", "text"):
                    if ok.get(k):
                        ok[k] = (
                            hide_secret(_check_maths(ok[k], notes), secret)
                            if secret
                            else _check_maths(ok[k], notes)
                        )
                items.append(ok)
            else:
                dropped += 1
        cap = _check_maths(_text(st.get("caption"), 220), notes)
        if secret:
            cap = hide_secret(cap, secret)
        if items or cap:
            steps.append({"caption": cap, "add": items, "clear": bool(st.get("clear"))})
    if dropped:
        notes.append(f"Scene: {dropped} item(s) the app can't draw were left out")
    # the tile budget, per step as drawn (cumulative)
    shown = 0
    for st in steps:
        shown = 0 if st["clear"] else shown
        shown += sum(int(i["w"] * i["h"]) for i in st["add"] if i["type"] == "tiles")
        if shown > MAX_TILES:
            return None, notes + ["Scene refused: too many tiles to draw clearly"]
    if not steps or not any(st["add"] for st in steps):
        return None, notes + ["Scene refused: nothing to draw"]
    return {"title": _text(scene.get("title"), 60) or "Watch it", "steps": steps}, notes
