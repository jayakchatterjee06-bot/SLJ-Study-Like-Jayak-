"""Choose the practice questions for a lesson from its mastery state, and say why."""

from dataclasses import dataclass

from app.features.curriculum.models import AssessmentItem
from app.features.mastery.engine import LessonMastery, observations
from app.features.practice.attempt import Attempt


@dataclass(frozen=True)
class PracticePlan:
    item_ids: list[str]
    reason: str
    strategy: str  # first_steps | rebuild | stretch


def _order(pool: list[AssessmentItem], last_seen: dict[str, str]) -> list[AssessmentItem]:
    """Questions you have not met first, then the ones you saw longest ago."""
    return sorted(pool, key=lambda i: (last_seen.get(i.id, ""), i.difficulty))


def plan_practice(
    items: list[AssessmentItem], mastery: LessonMastery, attempts: list[Attempt], lesson_id: str
) -> PracticePlan:
    practice = [i for i in items if i.role == "practice" and i.group == lesson_id]
    last_seen = {o.item_id: o.ts for o in observations(attempts, lesson_id)}
    core = [i for i in practice if i.variant == "core"]
    near = [i for i in practice if i.variant == "near"]
    transfer = [i for i in practice if i.variant == "transfer"]
    chosen: list[AssessmentItem] = []

    def take(pool: list[AssessmentItem], n: int) -> None:
        for item in _order([i for i in pool if i not in chosen], last_seen)[:n]:
            chosen.append(item)

    if mastery.state in ("new", "exploring"):
        strategy, size = "first_steps", 6
        reason = (
            "You are at the start of this lesson, so these questions begin gently and build up."
        )
        take(near, 1)
        take([i for i in core if i.difficulty <= 2], size - len(chosen) - 1)
        take([i for i in core if i.difficulty == 3], 1)
    elif mastery.state == "developing":
        strategy, size = "rebuild", 8
        aimed = [i for i in near if set(i.targets) & set(mastery.repeated_tags)]
        if aimed:
            take(aimed, 2)
            reason = (
                "A mix-up came up more than once, so you start with an easier question aimed at "
                "it, then build back up."
            )
        elif mastery.repeated_tags:
            # Say only what is true: no easier question is written for this exact mix-up.
            reason = (
                "A mix-up came up more than once. There is no easier question written for that "
                "exact one yet, so these begin easier and build back up; the lesson explains it."
            )
        else:
            reason = (
                "You are getting there, so these begin with an easier question and build back up."
            )
        take(near, 1)
        take([i for i in core if i.difficulty <= 2], 5)
        take([i for i in core if i.difficulty == 3], 1)
    else:
        strategy, size = "stretch", 8
        reason = "You are doing well, so these are harder and apply the idea in new settings."
        take([i for i in core if i.difficulty >= 2], 5)
        take(transfer, 2)
        # Still short (a lesson with few hard questions)? Use the hardest of the rest, never an
        # easier "near" question.
        harder_first = sorted([i for i in core if i not in chosen], key=lambda i: -i.difficulty)
        chosen.extend(harder_first[: max(0, size - len(chosen))])
    # Fill any gap from the rest, but a learner who is doing well is never given an easier question.
    fill = core + transfer if strategy == "stretch" else core + near + transfer
    take(fill, max(0, size - len(chosen)))
    chosen = chosen[:size]
    chosen.sort(key=lambda i: (i.variant == "transfer", i.difficulty))
    return PracticePlan([i.id for i in chosen], reason, strategy)
