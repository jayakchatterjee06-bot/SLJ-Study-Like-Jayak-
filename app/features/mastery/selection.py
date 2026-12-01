"""Choose the practice questions for a lesson from its mastery state, and say why."""

from dataclasses import dataclass

from app.features.curriculum.models import AssessmentItem, MemoryBridge
from app.features.mastery.engine import LessonMastery, observations
from app.features.practice.attempt import Attempt
from app.features.session_memory.scheduling import gap_for, place, recall_level, recall_results

FLAWED_GAP = 2  # sessions on a lesson between two flawed questions


@dataclass(frozen=True)
class BridgePlacement:
    """A value to remember: stored by `store_item`, needed again by `reuse_item`."""

    id: str
    store_item: str
    reuse_item: str
    label: str
    gap: int  # questions between the two


@dataclass(frozen=True)
class PracticePlan:
    item_ids: list[str]
    reason: str
    strategy: str  # first_steps | rebuild | stretch
    bridges: tuple[BridgePlacement, ...] = ()


def _order(pool: list[AssessmentItem], last_seen: dict[str, str]) -> list[AssessmentItem]:
    """Questions you have not met first, then the ones you saw longest ago."""
    return sorted(pool, key=lambda i: (last_seen.get(i.id, ""), i.difficulty))


def plan_practice(
    items: list[AssessmentItem],
    mastery: LessonMastery,
    attempts: list[Attempt],
    lesson_id: str,
    bridges: list[MemoryBridge] | None = None,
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
    flawed_item = None
    if mastery.state not in ("new", "exploring"):
        trap_item = _pick_trap(practice, mastery, attempts, lesson_id, last_seen)
        if trap_item:
            chosen.append(trap_item)
            chosen.sort(key=lambda i: (i.variant == "transfer", i.difficulty))
            reason += " One question is built around a common trap."
        flawed_item = _pick_flawed(practice, attempts, lesson_id)
    ids = [i.id for i in chosen]
    if flawed_item:
        # Never first and never last: somewhere in the middle of the set.
        ids.insert(max(1, len(ids) // 2), flawed_item.id)
    placements: list[BridgePlacement] = []
    mine = [b for b in bridges or [] if b.group == lesson_id]
    if mine and mastery.state not in ("new", "exploring"):
        bridge = mine[0]
        gap = gap_for(recall_level(recall_results(attempts, bridges or [])))
        ids, used = place(ids, bridge.store_item, bridge.reuse_item, gap)
        placements.append(
            BridgePlacement(bridge.id, bridge.store_item, bridge.reuse_item, bridge.label, used)
        )
        reason += " One value is stored early and comes back a few questions later."
    return PracticePlan(ids, reason, strategy, tuple(placements))


def _sessions(attempts: list[Attempt], lesson_id: str) -> list[tuple[str, list[Attempt]]]:
    """This lesson's practice sessions, oldest first, with their attempts."""
    by_session: dict[str, list[Attempt]] = {}
    for a in attempts:
        if a.group == lesson_id and a.source in ("practice", "flawed", "spot"):
            by_session.setdefault(a.session_id, []).append(a)
    return sorted(by_session.items(), key=lambda kv: min(a.ts for a in kv[1]))


def _pick_trap(
    practice: list[AssessmentItem],
    mastery: LessonMastery,
    attempts: list[Attempt],
    lesson_id: str,
    last_seen: dict[str, str],
) -> AssessmentItem | None:
    """At most one trap question, and not in two sessions in a row, so it stays occasional."""
    traps = [i for i in practice if i.variant == "trap"]
    if not traps:
        return None
    sessions = _sessions(attempts, lesson_id)
    if sessions and any(a.item_id in {t.id for t in traps} for a in sessions[-1][1]):
        return None
    aimed = [t for t in traps if set(t.targets) & set(mastery.repeated_tags)]
    return _order(aimed or traps, last_seen)[0]


def _pick_flawed(
    practice: list[AssessmentItem], attempts: list[Attempt], lesson_id: str
) -> AssessmentItem | None:
    """At most one flawed question, and only after at least two sessions since the last one."""
    flawed = [i for i in practice if i.variant == "flawed"]
    if not flawed:
        return None
    seen = {a.item_id: a.ts for a in attempts if a.source in ("flawed", "spot")}
    unseen = [i for i in flawed if i.id not in seen]
    sessions = _sessions(attempts, lesson_id)
    last_flawed = max((seen[i.id] for i in flawed if i.id in seen), default="")
    since = sum(1 for _, group in sessions if min(a.ts for a in group) > last_flawed)
    if last_flawed and since < FLAWED_GAP:
        return None
    pool = unseen or flawed
    return sorted(pool, key=lambda i: (seen.get(i.id, ""), i.id))[0]
