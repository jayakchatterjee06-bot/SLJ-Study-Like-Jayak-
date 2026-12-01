"""Choose the practice questions for a lesson from its mastery state, and say why."""

import hashlib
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
    think: tuple[str, ...] = ()  # questions that ask "how are you thinking about this?"


def _order(pool: list[AssessmentItem], last_seen: dict[str, str]) -> list[AssessmentItem]:
    """Questions you have not met first, then the ones you saw longest ago."""
    # Among questions equally new or old, ordinary ones come before the spare "extra" ones, so a
    # first set looks as expected and the spare ones fill in once those have been seen.
    return sorted(pool, key=lambda i: (last_seen.get(i.id, ""), i.variant == "extra", i.difficulty))


def plan_practice(
    items: list[AssessmentItem],
    mastery: LessonMastery,
    attempts: list[Attempt],
    lesson_id: str,
    bridges: list[MemoryBridge] | None = None,
) -> PracticePlan:
    practice = [i for i in items if i.role == "practice" and i.group == lesson_id]
    last_seen = {o.item_id: o.ts for o in observations(attempts, lesson_id)}
    core = [i for i in practice if i.variant in ("core", "extra")]
    near = [i for i in practice if i.variant == "near"]
    transfer = [i for i in practice if i.variant == "transfer"]
    chosen: list[AssessmentItem] = []
    sessions_so_far = _sessions(attempts, lesson_id)
    # What the learner saw last time: it comes back only if there is nothing else to choose.
    recent = {a.item_id for a in sessions_so_far[-1][1]} if sessions_so_far else set()

    def take(pool: list[AssessmentItem], n: int) -> None:
        left = [i for i in pool if i not in chosen]
        fresh = _order([i for i in left if i.id not in recent], last_seen)
        again = _order([i for i in left if i.id in recent], last_seen)
        for item in (fresh + again)[:n]:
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
        rest = [i for i in core if i not in chosen]
        harder_first = sorted(
            rest, key=lambda i: (i.id in recent, last_seen.get(i.id, ""), -i.difficulty)
        )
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
    sessions = _sessions(attempts, lesson_id)
    reuse_ids = {b.reuse_item for b in mine}
    # Occasional: not in two sessions in a row, and the pairs take turns.
    had_one_last_time = bool(sessions) and any(a.item_id in reuse_ids for a in sessions[-1][1])
    if mine and mastery.state not in ("new", "exploring") and not had_one_last_time:
        bridge = sorted(mine, key=lambda b: (last_seen.get(b.reuse_item, ""), b.id))[0]
        gap = gap_for(recall_level(recall_results(attempts, bridges or [])))
        ids, used = place(ids, bridge.store_item, bridge.reuse_item, gap)
        placements.append(
            BridgePlacement(bridge.id, bridge.store_item, bridge.reuse_item, bridge.label, used)
        )
        reason += " One value is stored early and comes back a few questions later."
    asks = tuple(_asks_to_think(ids, items, attempts))
    return PracticePlan(ids, reason, strategy, tuple(placements), asks)


def _asks_to_think(
    ids: list[str], items: list[AssessmentItem], attempts: list[Attempt]
) -> list[str]:
    """About one question in three that has no authored prompt asks it, chosen by a fixed rule
    (not chance) from the question and the learner's history. Flawed questions always ask, so
    asking is never a sign that a question is flawed."""
    by_id = {i.id: i for i in items}
    chosen = []
    for position, item_id in enumerate(ids):
        item = by_id[item_id]
        if position == 0 or item.thinking or item.flaw or item.difficulty < 2:
            continue
        digest = hashlib.sha1(f"{item_id}:{len(attempts)}".encode()).digest()
        if digest[0] % 3 == 0:
            chosen.append(item_id)
    return chosen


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
    """At most one flawed question per set, each one shown once only (a catch that has been
    revealed teaches nothing a second time), and not in two sessions close together."""
    flawed = [i for i in practice if i.variant == "flawed"]
    seen = {a.item_id: a.ts for a in attempts if a.source in ("flawed", "spot")}
    unseen = [i for i in flawed if i.id not in seen]
    if not unseen:
        return None
    sessions = _sessions(attempts, lesson_id)
    last_flawed = max((seen[i.id] for i in flawed if i.id in seen), default="")
    since = sum(1 for _, group in sessions if min(a.ts for a in group) > last_flawed)
    if last_flawed and since < FLAWED_GAP:
        return None
    return sorted(unseen, key=lambda i: i.id)[0]
