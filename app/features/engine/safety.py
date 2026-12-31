r"""Masks personal details in text a learner types, before it is stored or sent to a model.

The phone pattern is SLJ's own: the source's `(?:\+?\d[\s-]?){10,}` masked lists of numbers
such as the square numbers. The other two patterns are the source's.

Ported from Quest Companion v68.3 (backend/app/safety.py).
"""

import re

PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
    (
        # 10 to 13 digits in a row, or a usual written shape, with an optional country code or 0.
        # It must not be part of a longer run of numbers or of a decimal.
        re.compile(
            r"(?<!\d)(?<!\d\.)(?<!\d[\s-])"
            r"(?:\+\d{1,3}[\s-]?|0)?"
            r"(?:\d{10,13}|\d{5}[\s-]\d{5}|\d{3}[\s-]\d{3}[\s-]\d{4}|\d{4}[\s-]\d{3}[\s-]\d{3})"
            r"(?!\.?\d)(?![\s-]\d)"
        ),
        "[phone]",
    ),
    (
        re.compile(r"\b(?:my|i go to|i study at)\s+(?:school|address)\s+(?:is\s+)?[^.,!?]+", re.I),
        "[school/address]",
    ),
]


def mask_pii(text: str) -> tuple[str, bool]:
    """The text with personal details replaced by labels, and whether anything was replaced."""
    found = False
    for pat, repl in PATTERNS:
        text, n = pat.subn(repl, text)
        found = found or n > 0
    return text, found
