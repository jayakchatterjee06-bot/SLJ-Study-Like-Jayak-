"""Checks a mini-lesson the AI wrote, step by step, before a child sees it.

The AI may teach any way the child asks (another example, money, cricket, a pattern, simpler...).
Here every sum it writes is recalculated, every picture must be drawable for this topic, and nothing
may give away the child's own answer. Wrong steps are dropped; if too few survive, the caller falls
back to the teacher-written lesson.

Ported from Quest Companion v68.3 (backend/app/lesson_check.py).
"""

from __future__ import annotations

import ast
import operator
import re
from collections.abc import Callable
from typing import Any

OPS: dict[type[ast.operator], Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}

# what each topic's picture can show (told to the AI, and enforced here)
PICTURES = {
    "square_tiles": 'a square of tiles {"n": side 1-12}, or a rectangle of tiles {"rows": 1-12, "cols": 1-12}',
    "number_line": 'a number line move: {"a": start, "b": amount} (whole numbers -30..30)',
    "grid": 'a coordinate grid point: {"x": -6..6, "y": -6..6}',
    "grid_mid": 'two points and their midpoint: {"x1", "y1", "x2", "y2"} (-6..6, x1 + x2 and y1 + y2 even)',
}


def picture_kind(cid: str) -> str:
    return (
        "square_tiles"
        if cid.startswith("sq_")
        else "number_line"
        if cid.startswith("int_")
        else "grid_mid"
        if cid == "co_mid"
        else "grid"
    )


def _eval(node: ast.AST) -> Any:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _eval(node.operand)
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        a, b = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(b) > 6:
            raise ValueError("power too big")
        return OPS[type(node.op)](a, b)
    raise ValueError("not arithmetic")


def value(expr: str) -> float | None:
    """'3 + 3 + 3' -> 9; '(-2) × 3' -> -6; '4²' -> 16. None if it is not plain arithmetic."""
    t = (
        expr.replace("**", "")
        .replace("−", "-")
        .replace("–", "-")
        .replace("×", "*")
        .replace("÷", "/")
        .replace("²", "**2")
        .replace("³", "**3")
    )
    t = re.sub(r"(?<=\d)\s*[xX]\s*(?=[\d(-])", "*", t)
    t = t.strip().strip(".,:;!?")
    if not re.fullmatch(r"[\d\s+\-*/().]+", t) or not re.search(r"\d", t):
        return None
    try:
        return float(_eval(ast.parse(t, mode="eval")))
    except Exception:
        return None


EQ = re.compile(r"[-−(\d][\d\s+\-−×xX*÷/()²³.]*(?:=\s*[-−(]?[\d\s+\-−×xX*÷/()²³.]*\d[)]?)+")


def sums_ok(text: str) -> tuple[bool, list[str]]:
    """Every 'a = b = c' in the text must be true. Returns (ok, the equations found)."""
    found: list[str] = []
    plain = text.replace("**", "")
    plain = re.sub(
        r"(?<!\d)\.|\.(?!\d)", " ; ", plain
    )  # full stops end a sum; only decimals keep their point
    plain = re.sub(r"[₹$€£]", "", plain)
    for m in EQ.finditer(plain):
        parts = [p for p in m.group(0).split("=")]
        vals = [value(p) for p in parts]
        known = [v for v in vals if v is not None]
        if len(known) >= 2:
            found.append(m.group(0).strip())
            if any(abs(v - known[0]) > 1e-9 for v in known):
                return False, found
    return True, found


def picture(cid: str, pic: Any) -> dict[str, Any] | None:
    """The AI's picture for a step, made safe for this topic's widget (or None)."""
    if not isinstance(pic, dict) or not pic:
        return None
    try:
        g = {
            k: int(round(float(v)))
            for k, v in pic.items()
            if k in ("n", "a", "b", "x", "y", "x1", "y1", "x2", "y2", "rows", "cols")
        }
    except (TypeError, ValueError):
        return None
    kind = picture_kind(cid)
    if kind == "square_tiles" and 1 <= g.get("rows", 0) <= 12 and 1 <= g.get("cols", 0) <= 12:
        return {"rows": g["rows"], "cols": g["cols"]}
    if kind == "square_tiles" and 1 <= g.get("n", 0) <= 12:
        n = g["n"]
        return (
            {"n": n, "N": n * n}
            if cid == "sq_root"
            else {"n": n, "n1": n + 1}
            if cid == "sq_grow"
            else {"n": n}
        )
    if kind == "number_line" and "a" in g and "b" in g and abs(g["a"]) <= 30 and abs(g["b"]) <= 30:
        if cid == "int_mul" and not 1 <= g["b"] <= 10:
            return None
        return {"a": g["a"], "b": g["b"]}
    if kind == "grid" and "x" in g and "y" in g and abs(g["x"]) <= 6 and abs(g["y"]) <= 6:
        return {"x": g["x"], "y": g["y"]}
    if (
        kind == "grid_mid"
        and all(k in g for k in ("x1", "y1", "x2", "y2"))
        and max(abs(g[k]) for k in ("x1", "y1", "x2", "y2")) <= 6
        and (g["x1"] + g["x2"]) % 2 == 0
        and (g["y1"] + g["y2"]) % 2 == 0
    ):
        return {
            **{k: g[k] for k in ("x1", "y1", "x2", "y2")},
            "x": (g["x1"] + g["x2"]) // 2,
            "y": (g["y1"] + g["y2"]) // 2,
        }
    return None


SQ_SIZE = re.compile(
    r"(?<![\d.])(\d{1,2})\s*(?:by|×|x|\*)\s*(\d{1,2})(?![\d.])(?!\s*(?:=|is)\s*\d+\.)|\b(\d{1,2})\s+rows?\s+of\s+(\d{1,2})\b",
    re.I,
)


def size_picture(cid: str, text: str) -> dict[str, Any] | None:
    """A step that names a square ('a 1 by 1 square', '3 × 3 = 9') but no picture: draw THAT square for the step,
    so the picture follows the board (instead of the child's own problem)."""
    if picture_kind(cid) != "square_tiles" or cid in ("sq_root", "sq_grow", "sq_units"):
        return None
    plain = text.replace("**", "")
    if re.search(r"\d\.\d", plain) or not re.search(
        r"\b(squares?|tiles?|grid|rows?|columns?|by)\b", plain, re.I
    ):
        return None  # decimals, or a sum that isn't about a square of tiles: no picture
    for m in SQ_SIZE.finditer(plain):
        first, second = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        a, b = int(first), int(second)
        if a == b and 1 <= a <= 12:
            return {"n": a}
        if a != b and 1 <= a <= 12 and 1 <= b <= 12:
            return {"rows": a, "cols": b}
    return None


def check(cid: str, steps: Any, leak_ok: Callable[[str], tuple[bool, str]]) -> dict[str, Any]:
    """steps from the AI -> {lines, frames, dropped, reasons}. leak_ok(text) -> (ok, why) is the tutor's answer guard."""
    lines: list[str] = []
    frames: list[dict[str, Any] | None] = []
    dropped = 0
    reasons: list[str] = []
    last_pic: dict[str, Any] | None = None
    for st in (steps or [])[:7]:
        if not isinstance(st, dict):
            dropped += 1
            continue
        say = re.sub(r"\s+", " ", str(st.get("say") or "")).strip()
        math = str(st.get("math") or "").strip()
        text = f"{say} {math}".strip()
        if not say or len(say.split()) > 26:
            dropped += 1
            reasons.append("too long")
            continue
        ok, eqs = sums_ok(text)
        if math and value(math.split("=")[0]) is not None and "=" not in math:
            ok = False
        if not ok:
            dropped += 1
            reasons.append(f"wrong sum in: {text[:60]}")
            continue
        good, why = leak_ok(text)
        if not good:
            dropped += 1
            reasons.append(why)
            continue
        sc = scene(st.get("draw"))
        pic: dict[str, Any] | None
        if sc:
            good, why = drawing_matches(text, sc)
            if not good:
                dropped += 1
                reasons.append(why)
                continue
            pic = {"_draw": sc["shapes"]}
        else:
            pic = picture(cid, st.get("picture")) or size_picture(cid, text) or last_pic
        last_pic = pic
        line = say + (f" **{math}**" if math and math not in say else "")
        lines.append(line)
        frames.append(pic)
    return {"lines": lines, "frames": frames, "dropped": dropped, "reasons": reasons}


# ---------- free drawings by the AI ("draw"), for anything the topic's own picture cannot show ----------
# The AI describes a drawing as a short list of shapes on a 400 x 300 whiteboard. The app draws it itself
# (no code from the AI ever runs), and checks the parts that carry maths: grids and dots are counted.
SHAPES = {"grid", "dots", "rect", "circle", "wedge", "polygon", "line", "arrow", "text"}
COLOURS = {
    "blue",
    "green",
    "red",
    "orange",
    "yellow",
    "purple",
    "pink",
    "teal",
    "brown",
    "grey",
    "black",
    "white",
}
DRAW_HELP = (
    '{"draw": [shapes]} on a 400 x 300 board. Shapes: '
    '{"grid": [x, y, rows, cols], "size": cell px, "colour": ...} (countable tiles); '
    '{"dots": [x, y, count], "per_row": n, "colour": ...} (countable items: balls, coins, people); '
    '{"rect": [x, y, w, h]}, {"circle": [cx, cy, r]}, {"wedge": [cx, cy, r, from_deg, to_deg]} (pizza/pie slice), '
    '{"polygon": [[x, y], ...]} (triangles, shapes), {"line": [x1, y1, x2, y2]}, {"arrow": [x1, y1, x2, y2]}, '
    '{"text": [x, y, "short label"]}. Optional "colour" (blue, green, red, orange, yellow, purple, pink, teal, '
    'brown, grey, black) and "fill": true/false. Max 30 shapes. Labels max 4 words.'
)


def _num(v: Any, lo: float = -50, hi: float = 450) -> float | None:
    try:
        f = float(v)
        return f if lo <= f <= hi else None
    except (TypeError, ValueError):
        return None


def scene(raw: Any) -> dict[str, Any] | None:
    """Clean an AI drawing: known shapes only, numbers in range, short plain labels. Returns {shapes, counts} or None."""
    if isinstance(raw, dict):
        raw = raw.get("draw") or raw.get("shapes")
    if not isinstance(raw, list) or not raw:
        return None
    out: list[dict[str, Any]] = []
    grids: list[tuple[int, int]] = []
    dots: list[int] = []
    for sh in raw[:30]:
        if not isinstance(sh, dict):
            continue
        kind = next((k for k in sh if k in SHAPES), None)
        if not kind:
            continue
        v: Any = sh[kind]
        col: str | None = str(sh.get("colour") or sh.get("color") or "").lower()
        col = col if col in COLOURS else None
        fill = bool(sh.get("fill", kind in ("grid", "dots", "wedge")))
        try:
            if kind == "grid":
                x, y, r, c = (_num(a) for a in v[:4])
                size = _num(sh.get("size", 22), 6, 60)
                if (
                    x is None
                    or y is None
                    or r is None
                    or c is None
                    or size is None
                    or not (1 <= r <= 15 and 1 <= c <= 15)
                ):
                    continue
                rows, cols = int(r), int(c)
                grids.append((rows, cols))
                out.append(
                    {
                        "t": "grid",
                        "x": x,
                        "y": y,
                        "rows": rows,
                        "cols": cols,
                        "size": size,
                        "colour": col,
                    }
                )
            elif kind == "dots":
                x, y, n = (_num(a) for a in v[:3])
                per = int(_num(sh.get("per_row", 10), 1, 20) or 10)
                if x is None or y is None or n is None or not (1 <= n <= 60):
                    continue
                dots.append(int(n))
                out.append(
                    {"t": "dots", "x": x, "y": y, "count": int(n), "per_row": per, "colour": col}
                )
            elif kind in ("rect", "line", "arrow"):
                a = [_num(q) for q in v[:4]]
                if None in a or len(a) < 4:
                    continue
                out.append({"t": kind, "p": a, "colour": col, "fill": fill})
            elif kind == "circle":
                a = [_num(q) for q in v[:3]]
                if None in a or len(a) < 3 or (a[2] or 0) <= 0:
                    continue
                out.append({"t": "circle", "p": a, "colour": col, "fill": fill})
            elif kind == "wedge":
                a = [_num(q, -720, 720) for q in v[:5]]
                if None in a or len(a) < 5 or (a[2] or 0) <= 0:
                    continue
                out.append({"t": "wedge", "p": a, "colour": col, "fill": fill})
            elif kind == "polygon":
                pts = [
                    [_num(p[0]), _num(p[1])]
                    for p in v[:12]
                    if isinstance(p, (list, tuple)) and len(p) >= 2
                ]
                pts = [p for p in pts if None not in p]
                if len(pts) < 3:
                    continue
                out.append({"t": "polygon", "pts": pts, "colour": col, "fill": fill})
            elif kind == "text":
                x, y = _num(v[0]), _num(v[1])
                label = re.sub(r"[<>{}]", "", str(v[2]))[:28].strip()
                if x is None or y is None or not label or len(label.split()) > 6:
                    continue
                out.append({"t": "text", "x": x, "y": y, "text": label, "colour": col})
        except (TypeError, IndexError, KeyError):
            continue
    if not out:
        return None
    return {"shapes": out, "grids": grids, "dots": dots}


def drawing_matches(text: str, sc: dict[str, Any]) -> tuple[bool, str]:
    """If the step talks about 'a rows of b', 'a by b' or 'N balls', the drawing must show exactly that."""
    t = text.replace("**", "").lower()
    pairs = [(int(a), int(b)) for a, b in re.findall(r"(\d+)\s*(?:rows? of|by|x|×)\s*(\d+)", t)]
    if pairs and sc["grids"]:
        if not any((r, c) in pairs or (c, r) in pairs for r, c in sc["grids"]):
            return False, f"drawing shows {sc['grids']}, text says {pairs}"
    if sc["dots"] and not sc["grids"]:
        counts = [
            int(n)
            for n in re.findall(
                r"\b(\d+)\s+(?:balls?|coins?|dots?|people|players?|sweets?|marbles?|apples?|stars?|chairs?|plants?|trees?|items?)\b",
                t,
            )
        ]
        total = sum(sc["dots"])
        if counts and total not in counts and not set(sc["dots"]) & set(counts):
            return False, f"drawing has {sc['dots']} items, text says {counts}"
    return True, ""
