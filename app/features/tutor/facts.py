"""Deterministic checks on tutor text: arithmetic claims must be true, and the protected
final answer must not appear unless the learner has solved or been shown it."""

import ast
import re
from decimal import Decimal
from fractions import Fraction

_TERM = (
    r"[-−]?(?:\(\s*[-−]?\d{1,6}\s*\)|\d{1,6})"
    r"(?:\s*(?:²|³|\^\s*\(?\s*[-−]?\d{1,2}\s*\)?))?"
)
_EXPR = rf"{_TERM}(?:\s*[+\-−×x*/÷]\s*{_TERM})*"
_CHAIN = re.compile(rf"(?<![\w)(^/*+×÷.−-]){_EXPR}(?:\s*(?:=|equals)\s*{_EXPR})+(?![\d.])")
_SQUARED_WORD = re.compile(
    r"(\d{1,6})\s*squared\s*(?:is|equals|makes|gives)\s*(\d{1,12})(?![\d.×x*+])"
)
_ROOT = re.compile(
    r"(?:√|square root of)\s*\(?(\d{1,12})\)?\s*(?:=|is|equals)\s*(\d{1,6})(?![\d.])"
)


def _evaluate(expression: str) -> Fraction | None:
    cleaned = re.sub(r"\s*\^\s*", "**", expression)
    cleaned = cleaned.replace("²", "**2").replace("³", "**3").replace("×", "*").replace("÷", "/")
    cleaned = cleaned.replace("−", "-")
    cleaned = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", cleaned)
    try:
        tree = ast.parse(cleaned.strip(), mode="eval")
    except SyntaxError:
        return None

    def walk(node: ast.AST) -> Fraction:
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return Fraction(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -walk(node.operand)
        if isinstance(node, ast.BinOp):
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Pow):
                if right.denominator != 1 or abs(right) > 12 or abs(left) > 1000:
                    raise ValueError("power too large")
                if left == 0 and right < 0:
                    raise ValueError("zero to a negative power")
                return left ** int(right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div) and right != 0:
                return left / right
        raise ValueError("unsupported expression")

    try:
        return walk(tree)
    except (ValueError, RecursionError, OverflowError):
        return None


def wrong_claims(text: str) -> list[str]:
    """Return every arithmetic claim in the text that is false."""
    problems: list[str] = []
    for match in _CHAIN.finditer(text):
        parts = re.split(r"\s*(?:=|equals)\s*", match.group(0))
        values = [_evaluate(part) for part in parts]
        if None not in values and len(set(values)) > 1:
            problems.append(match.group(0))
    for a, b in _SQUARED_WORD.findall(text):
        if int(a) ** 2 != int(b):
            problems.append(f"{a} squared is {b}")
    for a, b in _ROOT.findall(text):
        if int(b) ** 2 != int(a):
            problems.append(f"root of {a} is {b}")
    return problems


def numbers_in(text: str) -> set[str]:
    found = re.findall(r"(?<![\d.])\d+(?:\.\d+)?(?!\d)(?!\.\d)", text)
    return {format(Decimal(n).normalize(), "f") for n in found}


def leaks_answer(text: str, protected: set[str]) -> bool:
    return bool(protected & numbers_in(text))
