"""Deterministic answer checking and misconception detection. Never uses an AI model."""

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Literal

from app.features.curriculum.models import AssessmentItem

Status = Literal["correct", "incorrect", "invalid"]
GENERIC_FEEDBACK = "Take another look at the question. A hint can help if you would like one."


@dataclass(frozen=True)
class CheckResult:
    status: Status
    misconception_tags: tuple[str, ...] = field(default_factory=tuple)
    feedback: str | None = None
    visual: str = "none"


def parse_number(text: str) -> Fraction | None:
    """Parse a typed number: whole, decimal or a simple fraction such as 1/8 or -3/4."""
    cleaned = text.strip().replace("\u2212", "-").replace(",", "").replace(" ", "")
    try:
        if re.fullmatch(r"-?\d{1,12}/\d{1,12}", cleaned):
            top, bottom = cleaned.split("/")
            return Fraction(int(top), int(bottom)) if int(bottom) else None
        if re.fullmatch(r"-?\d{1,12}(\.\d{1,6})?", cleaned):
            return Fraction(Decimal(cleaned))
    except (InvalidOperation, ValueError, ZeroDivisionError):
        return None
    return None


def check_answer(item: AssessmentItem, response: str) -> CheckResult:
    if item.type == "multiple_choice":
        return _check_choice(item, response.strip())
    value = parse_number(response)
    if value is None:
        return CheckResult(
            "invalid", feedback="Please type a number, like 49. Fractions like 1/8 are fine."
        )
    if value == item.answer:
        return CheckResult("correct")
    matches = [rule for rule in item.misconceptions if value in rule.wrong_answers()]
    if matches:
        return CheckResult(
            "incorrect",
            misconception_tags=tuple(rule.tag for rule in matches),
            feedback=matches[0].feedback,
            visual=matches[0].visual,
        )
    return CheckResult("incorrect", feedback=GENERIC_FEEDBACK)


def _check_choice(item: AssessmentItem, option_id: str) -> CheckResult:
    option = next((o for o in item.options if o.id == option_id), None)
    if option is None:
        return CheckResult("invalid", feedback="Please choose one of the answers.")
    if option.id == item.correct_option:
        return CheckResult("correct")
    tags = (option.misconception_tag,) if option.misconception_tag else ()
    return CheckResult("incorrect", tags, option.feedback or GENERIC_FEEDBACK)
