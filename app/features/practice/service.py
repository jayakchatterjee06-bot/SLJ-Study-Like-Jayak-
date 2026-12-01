"""Practice use cases. Projections here never expose answers, hints or solutions."""

from typing import Any

from app.features.curriculum.models import AssessmentItem
from app.features.practice.checker import check_answer

SETS: dict[str, tuple[str, str]] = {
    "warmup": ("Warm-up", "Squares as tiles: the basics, with a mix of question types."),
    "patterns": ("Squares and patterns", "Units digits, gaps between squares and handy shortcuts."),
    "roots": (
        "Square roots",
        "Prime factors, perfect squares and finding roots. Harder, Class 8 level.",
    ),
}


def set_list(items: list[AssessmentItem]) -> list[dict[str, Any]]:
    return [
        {
            "id": key,
            "title": title,
            "description": description,
            "count": sum(1 for i in items if i.role == "practice" and i.group == key),
        }
        for key, (title, description) in SETS.items()
    ]


def public_item(item: AssessmentItem) -> dict[str, Any]:
    thinking = None
    if item.thinking:
        thinking = {
            "prompt": item.thinking.prompt,
            # Verdicts and replies stay on the server until the learner chooses.
            "approaches": [{"id": a.id, "text": a.text} for a in item.thinking.approaches],
        }
    return {
        "id": item.id,
        "role": item.role,
        "type": item.type,
        "prompt": item.prompt,
        "difficulty": item.difficulty,
        "focus_n": item.focus_n,
        "options": [{"id": o.id, "text": o.text} for o in item.options],
        "hint_count": len(item.hints),
        "group": item.group,
        "thinking": thinking,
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


def explain(item: AssessmentItem, kind: str) -> dict[str, str]:
    """'idea' explains the thinking without the answer; 'intuition' is the full explanation."""
    return {"kind": kind, "text": item.idea if kind == "idea" else item.intuition}


def approach_choice(item: AssessmentItem, approach_id: str) -> dict[str, str] | None:
    if item.thinking is None:
        return None
    chosen = next((a for a in item.thinking.approaches if a.id == approach_id), None)
    if chosen is None:
        return None
    return {
        "verdict": chosen.verdict,
        "response": chosen.response,
        "best_method": item.thinking.best_method,
    }
