"""Deterministic checks on tutor text: arithmetic claims must be true, and the protected
final answer must not appear unless the learner has solved or been shown it."""

import ast
import re
from decimal import Decimal
from fractions import Fraction

_NUM = r"\d{1,7}(?:\.\d{1,6})?"
_TERM = (
    rf"[-−]?(?:\(\s*[-−]?{_NUM}\s*\)|{_NUM})"
    r"(?:\s*(?:²|³|\^\s*\(?\s*[-−]?\d{1,2}\s*\)?))?"
)
_OP = r"(?:[+−×*/÷]|-|(?<=[\d\s)²³])x(?=[\s\d(]))"
_EXPR = rf"{_TERM}(?:\s*{_OP}\s*{_TERM})*"
# A claim must be a whole expression: it may not start or stop in the middle of a number or a
# longer sum. A full stop, comma or bracket after it is fine ("12 × 10 = 130.").
_BEFORE = r"(?<![\w)^/*+×÷.−-])"
_AFTER = r"(?!\d)(?!\.\d)(?!\s*(?:[+−×*/÷=^²³]|-\s*\(?\d|x\s*\(?\d|equals\b))"
_CHAIN = re.compile(rf"{_BEFORE}{_EXPR}(?:\s*(?:=|equals)\s*{_EXPR})+{_AFTER}")
_FRAGMENT_ENDINGS = ("+", "-", "−", "×", "*", "/", "÷", "=", "^", "√", "∛", " of", " x", ")")
# Everyday wording is turned into symbols first, so "5 times 5 times 5 equals 125" is checked as
# one whole sum and not as the fragment "5 times 5 equals 125".
_WORD_SYMBOLS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?<=[\d)²³])\s+(?:times|multiplied by)\s+(?=[\d(−-])"), " × "),
    (re.compile(r"(?<=[\d)²³])\s+divided by\s+(?=[\d(−-])"), " ÷ "),
    (re.compile(r"(?<=[\d)²³])\s+plus\s+(?=[\d(−-])"), " + "),
    (re.compile(r"(?<=[\d)²³])\s+minus\s+(?=[\d(−-])"), " − "),
    (re.compile(r"(?<=[\d)²³])\s+(?:is|equals|makes|gives)\s+(?=[\d(−-])"), " = "),
]


def _symbols(text: str) -> str:
    for pattern, symbol in _WORD_SYMBOLS:
        text = pattern.sub(symbol, text)
    return text


_POWER_WORDS = re.compile(
    rf"(?:({_NUM})\s*(squared|cubed)|the (square|cube) of\s*({_NUM}))\s*"
    rf"(?:is|=|equals|makes|gives)\s*({_NUM})(?!\d)(?!\.\d)(?!\s*(?:[×x*+−]|-\s*\d))"
)
_ROOT = re.compile(
    rf"(√|∛|square root of|cube root of)\s*\(?({_NUM})\)?\s*(?:=|is|equals)\s*({_NUM})(?!\d)(?!\.\d)"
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
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return Fraction(str(node.value))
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
    symbolic = _symbols(text)
    for match in _CHAIN.finditer(symbolic):
        before = symbolic[: match.start()].rstrip()
        if before.endswith(_FRAGMENT_ENDINGS):
            continue  # the tail of a longer expression, or "root of 49 = 7": not a claim itself
        parts = re.split(r"\s*(?:=|equals)\s*", match.group(0))
        values = [_evaluate(part) for part in parts]
        if None not in values and len(set(values)) > 1:
            problems.append(match.group(0))
    for a, word, of_word, b, c in _POWER_WORDS.findall(text):
        base = Fraction(a or b)
        power = 2 if (word or of_word).startswith("square") else 3
        if base**power != Fraction(c):
            problems.append(f"{a or b} {word or of_word} is {c}")
    for sign, a, b in _ROOT.findall(text):
        power = 3 if sign in ("∛", "cube root of") else 2
        if Fraction(b) ** power != Fraction(a):
            problems.append(f"{sign} {a} is {b}")
    return problems


def numbers_in(text: str) -> set[str]:
    found = re.findall(r"(?<![\d.])\d+(?:\.\d+)?(?!\d)(?!\.\d)", text)
    return {format(Decimal(n).normalize(), "f") for n in found}


def leaks_answer(text: str, protected: set[str]) -> bool:
    return bool(protected & numbers_in(text))
