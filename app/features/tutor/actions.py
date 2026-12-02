"""Things a learner can ask the tutor to do besides answering a doubt: show a worked example, or
give a harder question. Both are served from checked, authored content, never made up on the
spot, so the steps and the answers are always right."""

import re
from typing import Any

from app.features.curriculum.models import AssessmentItem, Concept, WorkedExample
from app.features.practice import service as practice
from app.features.tutor import visuals

HARDER = re.compile(
    r"\bharder\b|more difficult|\btougher\b|challeng|too easy|that was easy|this is easy|"
    r"next level|advanced (?:question|one)|\bhard(?:er)? one\b",
    re.IGNORECASE,
)
EXAMPLE = re.compile(
    r"worked example|worked solution|show me (?:an? )?example|give me (?:an? )?example|"
    r"(?:an? )?example (?:of|please)|walk me through|show me (?:how|the steps)|step by step|"
    r"solve (?:one|a question|a problem) like|similar (?:question|problem)|show me (?:a )?solution|"
    r"(?:another|different|one more|more) (?:worked )?examples?",
    re.IGNORECASE,
)
MAX_WORDS = 20


def detect(message: str) -> str | None:
    """ "harder", "example" or None. A short message that clearly asks for one of the two."""
    if len(message.split()) > MAX_WORDS:
        return None
    if HARDER.search(message):
        return "harder"
    if EXAMPLE.search(message):
        return "example"
    return None


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def harder_question(
    concept: Concept, lesson_id: str, item: AssessmentItem | None, seen: set[str]
) -> dict[str, Any]:
    """The next harder question in this lesson that the learner has not met. Hidden spare
    questions are used, so a student who finds the lesson easy always has something new."""
    base = item.difficulty if item else 2
    pool = [
        i for i in concept.items
        if i.role == "practice" and i.group == lesson_id
        and i.variant in ("core", "extra", "transfer")
        and (item is None or i.id != item.id) and i.id not in seen
    ]  # fmt: skip
    harder = sorted((i for i in pool if i.difficulty > base), key=lambda i: (i.difficulty, i.id))
    if not harder:
        return {
            "reply": "You have already done the hardest questions I have for this lesson. "
            "I will add more. Meanwhile you could try the next lesson, or revise an earlier one.",
            "challenge": None,
        }
    chosen = harder[0]
    return {
        "reply": "Here is a harder one. Your current question stays where it is, so you can come "
        "back to it.",
        "challenge": practice.public_item(chosen),
    }


def worked_example(
    concept: Concept, lesson_id: str, protected: set[str], seen: set[str]
) -> dict[str, Any]:
    """A fully worked example of a similar question. It never contains a number the learner is
    still working out, so it cannot give away the answer to the open question."""
    pool = [e for e in concept.worked_examples if e.group == lesson_id]
    safe = [e for e in pool if not _numbers(_text(e)) & protected]
    if not safe:
        return {
            "reply": "I will show you a worked example once you have solved this question or "
            "asked to see its solution. Until then it could give your answer away.",
            "example": None,
        }
    fresh = [e for e in safe if e.id not in seen]
    chosen = (fresh or safe)[0]
    return {
        "reply": "Here is a worked example of a similar question. Go through it one step at a "
        "time.",
        "example": _payload(chosen),
    }


def _text(example: WorkedExample) -> str:
    return " ".join([example.question, *(s.text for s in example.steps)])


def _payload(example: WorkedExample) -> dict[str, Any]:
    steps = []
    for step in example.steps:
        shown = None
        if step.show:
            built = visuals.build(step.show.kind, step.show.params)
            if built and step.show.at < len(built.steps):
                shown = {**built.as_dict(), "at": step.show.at}
        steps.append({"text": step.text, "show": shown})
    return {"id": example.id, "title": example.title, "question": example.question, "steps": steps}
