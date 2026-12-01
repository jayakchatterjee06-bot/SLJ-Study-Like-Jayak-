"""Deterministic checks on tutor text: arithmetic claims must be true, and the protected
final answer must not appear unless the learner has solved or been shown it."""

import ast
import re
from decimal import Decimal

_TERM = r"[-−]?(?:\(\s*[-−]?\d{1,6}\s*\)|\d{1,6})(?:\s*(?:²|\^\s*2))?"
_EXPR = rf"{_TERM}(?:\s*[+\-−×x*]\s*{_TERM})*"
_CHAIN = re.compile(rf"(?<![\d.]){_EXPR}(?:\s*(?:=|equals)\s*{_EXPR})+(?![\d.])")
_SQUARED_WORD = re.compile(
    r"(\d{1,6})\s*squared\s*(?:is|equals|makes|gives)\s*(\d{1,12})(?![\d.×x*+])"
)
_ROOT = re.compile(
    r"(?:√|square root of)\s*\(?(\d{1,12})\)?\s*(?:=|is|equals)\s*(\d{1,6})(?![\d.])"
)


def _evaluate(expression: str) -> int | None:
    cleaned = re.sub(r"\s*\^\s*2|²", "**2", expression)
    cleaned = cleaned.replace("×", "*").replace("−", "-")
    cleaned = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", cleaned)
    try:
        tree = ast.parse(cleaned.strip(), mode="eval")
    except SyntaxError:
        return None

    def walk(node: ast.AST) -> int:
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -walk(node.operand)
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Pow):
                if isinstance(node.right, ast.Constant) and node.right.value == 2:
                    return walk(node.left) ** 2
                raise ValueError("only squares are supported")
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
        raise ValueError("unsupported expression")

    try:
        return walk(tree)
    except (ValueError, RecursionError):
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
