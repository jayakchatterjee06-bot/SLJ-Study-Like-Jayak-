"""Practice use cases. Projections here never expose answers, hints or solutions."""

import re
from typing import Any

from app.features.curriculum.models import AssessmentItem, Concept
from app.features.practice.checker import check_answer, parse_number


def is_regular(item: AssessmentItem) -> bool:
    """A practice question that belongs to a lesson's ordinary set: not a trap, not flawed."""
    return item.role == "practice" and item.variant in ("core", "near", "transfer")


def set_list(concept: Concept) -> list[dict[str, Any]]:
    """One practice set per built lesson. Questions for lessons not built yet stay hidden."""
    sets = []
    for lesson in concept.lessons:
        count = sum(1 for i in concept.items if is_regular(i) and i.group == lesson.id)
        if count:
            sets.append(
                {
                    "id": lesson.id,
                    "title": lesson.title,
                    "description": lesson.summary,
                    "count": count,
                }
            )
    return sets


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
        "lesson_id": item.group,
        "thinking": thinking,
    }


# Question-level objections only. Restating the question or planning the sum is not spotting the
# catch, so single words such as "negative" or "exact" are deliberately NOT enough on their own.
_NOTICING = [
    r"something(?:'s| is)? (?:wrong|off|odd|not right|fishy|strange|weird) (?:with|about|in) "
    r"(?:the|this|that) (?:question|problem|sum)",
    r"(?:the|this|that) (?:question|problem|sum) (?:is|looks|seems) (?:wrong|flawed|invalid|"
    r"impossible|odd|off|fishy|strange|weird|broken|incorrect)",
    r"(?:trick|flawed|invalid|impossible|bad) question",
    r"mistake in the question",
]


def reveal(item: AssessmentItem) -> dict[str, Any] | None:
    """The hidden catch of a flawed question, or None for an ordinary question."""
    flaw = item.flaw
    if flaw is None:
        return None
    return {
        "catch": flaw.catch,
        "repair": flaw.repair,
        "illustration": flaw.illustration.model_dump() if flaw.illustration else None,
        "naive_answer": str(item.answer),
    }


def flag(item: AssessmentItem) -> dict[str, Any]:
    """The learner says something is wrong with this question. Never penalises a mistaken flag."""
    found = reveal(item)
    if found is None:
        return {
            "flawed": False,
            "title": "This one is fine.",
            "message": "Take another look. Nothing is wrong with the question, and you lose "
            "nothing by trying.",
        }
    return {
        "flawed": True,
        "title": "You spotted the catch!",
        "message": "You noticed it before answering. A quiet mark is saved in your record.",
        "reveal": found,
    }


def notices_flaw(item: AssessmentItem, text: str) -> bool:
    """Does a typed thought name the catch of a flawed question? Deterministic, from authored
    patterns, so the check never depends on an AI model."""
    if item.flaw is None:
        return False
    patterns = [*_NOTICING, *item.flaw.noticing]
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def check(item: AssessmentItem, response: str) -> dict[str, Any]:
    if item.flaw is not None:
        value = parse_number(response)
        if value is None:
            return {
                "status": "invalid",
                "misconception_tags": [],
                "visual": "none",
                "feedback": "Please type a number, like 49. Fractions like 1/8 are fine.",
            }
        return {
            "status": "flawed",
            "misconception_tags": [],
            "feedback": "",
            "visual": "none",
            "matches_naive": value == item.answer,
            "reveal": reveal(item),
        }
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
    body = {"kind": kind, "text": item.idea if kind == "idea" else item.intuition}
    if kind == "intuition" and item.variant == "trap":
        body["trap_note"] = item.trap_note  # only once the question is resolved
    return body


def approach_choice(item: AssessmentItem, approach_id: str) -> dict[str, Any] | None:
    if item.thinking is None:
        return None
    chosen = next((a for a in item.thinking.approaches if a.id == approach_id), None)
    if chosen is None:
        return None
    body: dict[str, Any] = {
        "verdict": chosen.verdict,
        "response": chosen.response,
        "best_method": item.thinking.best_method,
    }
    if chosen.notices_flaw:
        body["spotted"] = True
        body["reveal"] = reveal(item)
    return body


def remember(concept: Concept, item_id: str) -> dict[str, Any] | None:
    """The "remember this answer" card shown once a question that comes back later is resolved."""
    bridge = next((b for b in concept.bridges if b.store_item == item_id), None)
    store = concept.item(item_id)
    if bridge is None or store is None or store.answer is None:
        return None
    return {
        "label": bridge.label,
        "value": str(store.answer.normalize()),
        "text": "You will need it again a few questions from now.",
    }


def remind(concept: Concept, item_id: str) -> dict[str, Any] | None:
    """The reminder for a reuse question. Using it adds a "hint used" mark and nothing else."""
    bridge = next((b for b in concept.bridges if b.reuse_item == item_id), None)
    if bridge is None:
        return None
    return {"label": bridge.label, "text": bridge.reminder}
