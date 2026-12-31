"""The maths audit: every "a op b = c" line the AI writes is recomputed; a wrong one is flagged on
screen, not hidden. Arithmetic is computed exactly with decimals (`safe_eval`).

Ported from Quest Companion v68.3 (backend/app/gpt_led.py).
"""

from __future__ import annotations

import ast
import re
from decimal import Decimal

NUM = r"\(?\s*-?\d+(?:\.\d+)?\s*\)?"

FRACS = {"½": "1/2", "⅓": "1/3", "⅔": "2/3", "¼": "1/4", "¾": "3/4", "⅕": "1/5", "⅛": "1/8"}
FRAC = re.compile("[" + "".join(FRACS) + "]")
SPAN = re.compile(r"[\d.\s+\-*/()^²³√=]+")


def _expr(part: str) -> str:
    e = part.strip().replace("²", "**2").replace("³", "**3").replace("^", "**")
    e = re.sub(r"√\s*\(", "sqrt(", e)
    e = re.sub(r"√\s*(\d+(?:\.\d+)?)", r"sqrt(\1)", e)
    return e


def _show(part: str) -> str:
    return part.strip().replace("**", "^").replace("*", "×").replace("/", "÷")


def audit(lines: list[str]) -> tuple[list[str], list[str]]:
    """Recompute the maths GPT wrote: every '=' chain of plain arithmetic ('3 × 3 × 3 = 27', '4² + 3² = 16 + 9 = 25',
    '0 = (3 + (−3)) × (−2) = …'), read WHOLE. Only a part that is clearly arithmetic is checked: '2√6', 's1 − 3',
    '≈' values, units and letters are left alone, so correct maths is never flagged. Wrong ones get a visible note."""
    out: list[str] = []
    flags: list[str] = []
    for ln in lines:
        plain = FRAC.sub(
            lambda m: f"({FRACS[m.group(0)]})", ln.replace("⁄", "/").replace("∕", "/")
        )  # v68.2: 3⁄4, ¾ are fractions
        plain = (
            plain.replace("**", "")
            .replace("−", "-")
            .replace("–", "-")
            .replace("×", "*")
            .replace("÷", "/")
            .replace("·", "*")
        )
        plain = re.sub(r"(?<=\d),(?=\d{2,3}\b)", "", plain)  # 1,296 and 1,00,000
        bad = None
        for m in SPAN.finditer(plain):
            span = m.group(0)
            if "=" not in span or not re.search(r"\d", span):
                continue
            parts = [
                x.rstrip().rstrip(".") for x in span.split("=")
            ]  # a full stop ends the sentence, not the number
            if m.start() > 0 and (plain[m.start() - 1].isalpha() or plain[m.start() - 1] in "≈|_"):
                parts[0] = ""  # 's1 - 3 = ...', 'x2 = ...': not plain arithmetic
            end = m.end()
            if end < len(plain) and (plain[end].isalpha() or plain[end] in "≈|%_"):
                parts[-1] = ""  # '= 2√6x', '= 24cm', '= 50%'
            vals: list[Decimal | None] = []
            for prt in parts:
                txt = prt.strip()
                ok = bool(re.search(r"\d", txt)) and not re.search(
                    r"\d\s*√|\d\s*\(|\)\s*\d", txt
                )  # 2√6, 3(4): skip
                vals.append(safe_eval(_expr(txt)) if ok else None)
            for k in range(len(parts) - 1):
                a, b = vals[k], vals[k + 1]
                if a is None or b is None:
                    continue
                stated = parts[k + 1].strip()
                places = len(stated.split(".")[1]) if re.fullmatch(r"-?\d+\.\d+", stated) else None
                same = (
                    (round(a, places) == round(b, places))
                    if places is not None
                    else abs(a - b) <= Decimal("0.000001") * max(Decimal(1), abs(a))
                )
                if not same:
                    good = (
                        format(a.normalize(), "f") if a == a.to_integral_value() else format(a, "f")
                    )
                    bad = f"{_show(parts[k])} = {_show(stated)} should be {good}"
        if bad:
            flags.append(bad)
            ln = f"{ln}  ⚠️ *engine check: {bad}*"
        out.append(ln)
    return out, flags


def safe_eval(expr: str) -> Decimal | None:
    """Arithmetic only (+ - * / ** sqrt, brackets, decimals), computed exactly with decimals. Anything else: None."""
    e = (
        str(expr)
        .replace("×", "*")
        .replace("÷", "/")
        .replace("^", "**")
        .replace("√", "sqrt")
        .replace("−", "-")
    )
    try:
        tree = ast.parse(e, mode="eval")
    except SyntaxError:
        return None

    def ev(n: ast.AST) -> Decimal:
        """Evaluates a small arithmetic expression safely (numbers and + − × ÷ only) to check GPT's maths."""
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return Decimal(str(n.value))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp) and isinstance(
            n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)
        ):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow):
                if b != int(b) or not 0 <= b <= 4:
                    raise ValueError
                return a ** int(b)
            if isinstance(n.op, ast.Div) and b == 0:
                raise ValueError
            return {ast.Add: a + b, ast.Sub: a - b, ast.Mult: a * b, ast.Div: a / b if b else a}[
                type(n.op)
            ]
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "sqrt" and len(n.args) == 1:
            v = ev(n.args[0])
            if v < 0:
                raise ValueError
            return v.sqrt()
        raise ValueError

    try:
        v = ev(tree)
        return v.quantize(Decimal("0.000001")).normalize() if abs(v) < 10**9 else None
    except Exception:  # noqa: BLE001
        return None
