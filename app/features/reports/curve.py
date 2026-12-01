"""Learning curve and plain-language progress report, built only from recorded attempts.

MVP1 curve = first-try accuracy per practice session. A session needs enough questions to
count, and a trend needs two such sessions, so one wrong answer never defines the learner.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

MIN_ITEMS_PER_SESSION = 4
CHANGE_THRESHOLD = 0.15
STEADY_LEVEL = 0.8


@dataclass(frozen=True)
class Attempt:
    session_id: str
    item_id: str
    correct: bool
    attempt_no: int
    hints_used: int
    misconception_tags: tuple[str, ...]
    ts: str
    source: str = "practice"
    group: str = ""


def build_curve(attempts: list[Attempt]) -> list[dict[str, Any]]:
    by_session: dict[str, list[Attempt]] = defaultdict(list)
    for attempt in attempts:
        if attempt.source == "practice":
            by_session[attempt.session_id].append(attempt)
    points: list[dict[str, Any]] = []
    for session_id, items in by_session.items():
        per_item: dict[str, list[Attempt]] = defaultdict(list)
        for attempt in items:
            per_item[attempt.item_id].append(attempt)
        # The first try of a question is its earliest attempt. This stays correct even if the
        # page was reloaded mid-question and the attempt counter started again.
        first = [min(v, key=lambda a: (a.ts, a.attempt_no)) for v in per_item.values()]
        if len(first) < MIN_ITEMS_PER_SESSION:
            continue
        points.append(
            {
                "session_id": session_id,
                "date": min(a.ts for a in items),
                "items": len(first),
                "first_try_correct": sum(1 for a in first if a.correct),
                "accuracy": round(sum(1 for a in first if a.correct) / len(first), 3),
                # Hints used on each question, counting hints taken after a wrong first try.
                "hints": sum(max(a.hints_used for a in v) for v in per_item.values()),
                "topic": "Squares and roots",
                "group": first[0].group,
            }
        )
    return sorted(points, key=lambda p: str(p["date"]))


def _top_misconception(attempts: list[Attempt], session_ids: list[str]) -> str | None:
    counts = Counter(
        tag
        for a in attempts
        if a.session_id in session_ids and not a.correct
        for tag in a.misconception_tags
    )
    tag, count = counts.most_common(1)[0] if counts else (None, 0)
    return tag if count >= 2 else None


def build_report(
    attempts: list[Attempt], points: list[dict[str, Any]], misconceptions: dict[str, str]
) -> dict[str, Any]:
    if not points:
        return {
            "headline": "No practice yet.",
            "improved": [],
            "flat_or_dropping": [],
            "next_steps": ["Try a practice session. Your curve starts after your first one."],
        }
    last = points[-1]
    tally = f"{last['first_try_correct']} of {last['items']} right on the first try"
    recent = [str(p["session_id"]) for p in points[-2:]]
    tag = _top_misconception(attempts, recent)
    next_steps: list[str] = []
    if tag:
        meaning = misconceptions.get(tag, tag).rstrip(".").lower()
        next_steps.append(
            f"One mix-up came up more than once: {meaning}. "
            "The Interact step of the lesson shows the difference."
        )
    improved: list[str] = []
    flat: list[str] = []
    if len(points) == 1:
        headline = f"First practice session: {tally}."
        flat.append("One session is a starting point, not a trend. Practise again to see a curve.")
    else:
        previous = points[-2]
        delta = float(last["accuracy"]) - float(previous["accuracy"])
        if delta >= CHANGE_THRESHOLD:
            headline = f"Moving up: {tally}."
            improved.append("You got more right on the first try than in your last session.")
        elif delta <= -CHANGE_THRESHOLD:
            headline = f"A dip this time: {tally}."
            flat.append("Fewer right on the first try than last session. One session can be off.")
        else:
            headline = f"Steady: {tally}."
            flat.append("About the same as your last session.")
        if int(last["hints"]) < int(previous["hints"]):
            improved.append("You used fewer hints than last time.")
    if float(last["accuracy"]) >= STEADY_LEVEL and not tag:
        next_steps.append(
            "Squares and square roots look solid. More topics come in later versions."
        )
    elif not tag:
        next_steps.append(
            "Practise again after a break, starting with questions where you used hints."
        )
    return {
        "headline": headline,
        "improved": improved,
        "flat_or_dropping": flat,
        "next_steps": next_steps[:2],
    }
