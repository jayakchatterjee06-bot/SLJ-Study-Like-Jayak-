"""Recall and reasoning insights (F10): plain-language lines for the progress report.

Supportive and actionable. Nothing here scores the learner or compares them with others, and a
reminder or a plan that did not work is never framed as failure.
"""

from collections import Counter
from typing import Any

from app.features.curriculum.models import Concept
from app.features.practice.attempt import Attempt
from app.features.session_memory.scheduling import gap_for, recall_level, recall_results

MIN_FOR_TREND = 4


def recall_insight(attempts: list[Attempt], concept: Concept) -> dict[str, Any]:
    results = recall_results(attempts, concept.bridges)
    total = len(results)
    recalled = sum(1 for r in results if r.recalled)
    gap = gap_for(recall_level(results))
    lines: list[str] = []
    if total:
        if recalled == total and total >= 2:
            lines.append(
                f"You remembered all {total} stored values without a reminder. "
                "Later sets leave a longer gap before a value comes back."
            )
        elif recalled * 2 < total:
            lines.append(
                f"You needed a reminder or a second try for {total - recalled} of {total} "
                "stored values. That is what reminders are for. Saying the value out loud, or "
                "writing it in your own words when it is stored, can help it stick."
            )
        else:
            lines.append(f"You remembered {recalled} of {total} stored values without a reminder.")
        if total >= MIN_FOR_TREND:
            half = total // 2
            early = sum(1 for r in results[:half] if r.recalled) / half
            late = sum(1 for r in results[half:] if r.recalled) / (total - half)
            if late >= early + 0.25:
                lines.append("Recall is getting better: later values stuck more often.")
            elif late <= early - 0.25:
                lines.append(
                    "Recall dipped a little lately. That is normal after a break, and the gap "
                    "will stay short until it settles."
                )
        lines.append(f"A stored value now comes back after about {gap} questions.")
    return {"total": total, "recalled": recalled, "gap": gap, "lines": lines}


def reasoning_insight(attempts: list[Attempt], concept: Concept) -> dict[str, Any]:
    """What the learner's choices in the 'how are you thinking about this?' prompt show."""
    verdicts: dict[tuple[str, str], str] = {}
    for item in concept.items:
        if item.thinking:
            for approach in item.thinking.approaches:
                verdicts[(item.id, approach.id)] = approach.verdict
    seen: set[tuple[str, str]] = set()
    counts: Counter[str] = Counter()
    for a in attempts:
        if a.source != "practice" or not a.approach or (a.session_id, a.item_id) in seen:
            continue
        seen.add((a.session_id, a.item_id))
        if a.approach in ("skipped", "typed", "noticed"):
            counts[a.approach] += 1
        else:
            counts[verdicts.get((a.item_id, a.approach), "unclear")] += 1
    sound, partial, wrong = counts["sound"], counts["partial"], counts["wrong"]
    chosen = sound + partial + wrong
    lines: list[str] = []
    if chosen >= 2:
        if wrong >= 2 and wrong > sound:
            lines.append(
                f"{wrong} of the {chosen} plans you picked before answering would not have "
                "worked. Before you start, try checking your plan against what the question "
                "actually asks."
            )
        elif sound >= 2 and sound >= wrong + partial:
            lines.append(
                f"Most plans you picked before answering were sound ({sound} of {chosen}). "
                "A good next step is to ask whether there is a quicker way."
            )
        elif partial >= 2:
            lines.append(
                f"{partial} of your plans would work but take longer than they need to. "
                "After you answer, look at the 'a good way to think about it' note."
            )
    if counts["skipped"] >= 3 and chosen < counts["skipped"]:
        lines.append(
            f"You skipped the 'how are you thinking' prompt {counts['skipped']} times. It is "
            "optional. On hard questions a few words about your plan can catch a wrong turn "
            "early."
        )
    return {
        "chosen": chosen,
        "sound": sound,
        "partial": partial,
        "wrong": wrong,
        "skipped": counts["skipped"],
        "lines": lines,
    }


def build_insights(attempts: list[Attempt], concept: Concept) -> dict[str, Any]:
    return {
        "recall": recall_insight(attempts, concept),
        "reasoning": reasoning_insight(attempts, concept),
    }
