"""Practice use cases. Projections here never expose answers, hints or solutions."""

from typing import Any

from app.features.curriculum.models import AssessmentItem
from app.features.practice.checker import check_answer


def public_item(item: AssessmentItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "role": item.role,
        "type": item.type,
        "prompt": item.prompt,
        "difficulty": item.difficulty,
        "focus_n": item.focus_n,
        "options": [{"id": o.id, "text": o.text} for o in item.options],
        "hint_count": len(item.hints),
    }


def check(item: AssessmentItem, response: str) -> dict[str, Any]:
    result = check_answer(item, response)
    body: dict[str, Any] = {
        "status": result.status,
        "misconception_tags": list(result.misconception_tags),
        "feedback": result.feedback,
        "visual": result.visual,
    }
    if result.status == "correct":
        body["explanation"] = item.correct_explanation
    return body


def hint(item: AssessmentItem, level: int) -> dict[str, Any] | None:
    """Staged hints, 1-based. Returns None when the level does not exist."""
    if not 1 <= level <= len(item.hints):
        return None
    return {"level": level, "text": item.hints[level - 1], "total": len(item.hints)}


def solution(item: AssessmentItem) -> dict[str, str]:
    return {"solution": item.solution}
