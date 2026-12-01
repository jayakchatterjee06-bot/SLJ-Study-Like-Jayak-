"""Memory-linked questions (F09): when a remembered value comes back, and how the gap grows.

A "bridge" stores the answer of one question and reuses it in a later question. The gap between
the two (questions in between) starts short and grows as the learner recalls values without a
reminder. Pure functions only, so the rules are easy to test.
"""

from collections import defaultdict
from dataclasses import dataclass

from app.features.curriculum.models import MemoryBridge
from app.features.practice.attempt import Attempt

GAP_LADDER = (2, 3, 4, 5)  # questions between storing and reusing, by recall level


@dataclass(frozen=True)
class Recall:
    bridge_id: str
    session_id: str
    ts: str
    recalled: bool  # right on the first try with no reminder and no hint


def recall_results(attempts: list[Attempt], bridges: list[MemoryBridge]) -> list[Recall]:
    """How each remembered value went, oldest first. A reminder counts as a hint, so a value
    that needed a reminder was not recalled (and nothing is held against the learner)."""
    by_reuse = {b.reuse_item: b for b in bridges}
    grouped: dict[tuple[str, str], list[Attempt]] = defaultdict(list)
    for a in attempts:
        if a.source == "practice" and a.item_id in by_reuse:
            grouped[(a.session_id, a.item_id)].append(a)
    results = []
    for (session_id, item_id), tries in grouped.items():
        first = min(tries, key=lambda a: (a.ts, a.attempt_no))
        results.append(
            Recall(
                by_reuse[item_id].id,
                session_id,
                first.ts,
                first.correct and first.hints_used == 0,
            )
        )
    return sorted(results, key=lambda r: r.ts)


def recall_level(results: list[Recall]) -> int:
    """Up one step for each value recalled, down one (never below the start) for each that was
    not. One miss never undoes much."""
    level = 0
    for result in results:
        level = min(level + 1, len(GAP_LADDER) - 1) if result.recalled else max(level - 1, 0)
    return level


def gap_for(level: int) -> int:
    return GAP_LADDER[max(0, min(level, len(GAP_LADDER) - 1))]


def place(ids: list[str], store: str, reuse: str, gap: int) -> tuple[list[str], int]:
    """Put the stored question and its reuse question into a plan, `gap` questions apart where
    the set is long enough. Returns the new order and the gap actually used."""
    natural = ids.index(store) if store in ids else 1
    base = [i for i in ids if i not in (store, reuse)]
    gap = max(1, min(gap, len(base)))
    s = max(0, min(natural, len(base) - gap))
    placed = [*base[:s], store, *base[s:]]
    r = min(s + gap + 1, len(placed))
    placed.insert(r, reuse)
    return placed, r - s - 1
