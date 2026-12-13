"""Mastery of each lesson, worked out from recorded attempts. Pure functions, no I/O."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from app.features.curriculum.models import AssessmentItem
from app.features.mastery.rules import DEFAULT_CONFIG, MasteryConfig
from app.features.practice.attempt import Attempt


@dataclass(frozen=True)
class Observation:
    """What happened to one question in one practice session."""

    session_id: str
    item_id: str
    ts: str
    day: str
    score: float
    hints: int
    solved_first_try: bool
    solved: bool
    wrong_tags: tuple[str, ...]
    approach: str
    time_ms: int


@dataclass(frozen=True)
class LessonMastery:
    lesson_id: str
    state: str
    score: float  # 0 to 1, weighted over the recent window
    questions: int  # distinct questions answered
    observations: int
    sessions: int
    repeated_tags: tuple[str, ...] = ()
    hint_rate: float = 0.0
    plans_sound: int = 0
    plans_wrong: int = 0
    median_seconds: int = 0
    reasons: tuple[str, ...] = field(default_factory=tuple)


def _day(ts: str) -> str:
    return ts[:10]


def observations(
    attempts: list[Attempt], lesson_id: str, config: MasteryConfig = DEFAULT_CONFIG
) -> list[Observation]:
    grouped: dict[tuple[str, str], list[Attempt]] = defaultdict(list)
    for a in attempts:
        # A starting-point check answer counts like a first-try practice answer.
        if a.source in ("practice", "assessment") and a.group == lesson_id:
            grouped[(a.session_id, a.item_id)].append(a)
    result = []
    for (session_id, item_id), tries in grouped.items():
        tries.sort(key=lambda a: (a.ts, a.attempt_no))
        first = tries[0]
        hints = max(a.hints_used for a in tries)
        solved = any(a.correct for a in tries)
        first_try = first.correct
        if first_try:
            score = (
                config.score_first_try_no_hints if hints == 0 else config.score_first_try_with_hints
            )
        elif solved:
            score = config.score_correct_after_retry
        else:
            score = config.score_not_solved
        wrong_tags = tuple(t for a in tries if not a.correct for t in a.misconception_tags)
        result.append(
            Observation(
                session_id=session_id,
                item_id=item_id,
                ts=first.ts,
                day=_day(first.ts),
                score=score,
                hints=hints,
                solved_first_try=first_try,
                solved=solved,
                wrong_tags=wrong_tags,
                approach=next((a.approach for a in tries if a.approach), ""),
                time_ms=max((a.time_ms for a in tries), default=0),
            )
        )
    return sorted(result, key=lambda o: o.ts)


def weighted_score(window: list[Observation], config: MasteryConfig = DEFAULT_CONFIG) -> float:
    if not window:
        return 0.0
    weights = [config.recency ** (len(window) - 1 - i) for i in range(len(window))]
    return sum(w * o.score for w, o in zip(weights, window, strict=True)) / sum(weights)


def repeated_tags(
    window: list[Observation], config: MasteryConfig = DEFAULT_CONFIG
) -> tuple[str, ...]:
    """Mix-ups that showed up in at least `repeat_count` different recent questions."""
    recent = window[-config.repeat_window :]
    seen: Counter[str] = Counter()
    for obs in recent:
        for tag in set(obs.wrong_tags):
            seen[tag] += 1
    return tuple(tag for tag, n in seen.most_common() if n >= config.repeat_count)


def _days_between(a: str, b: str) -> int:
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).days


def lesson_mastery(
    lesson_id: str,
    attempts: list[Attempt],
    items: dict[str, AssessmentItem],
    lesson_started: bool = False,
    config: MasteryConfig = DEFAULT_CONFIG,
) -> LessonMastery:
    obs = observations(attempts, lesson_id, config)
    if not obs:
        state = "exploring" if lesson_started else "new"
        why = (
            "You have started the lesson but not practised yet."
            if lesson_started
            else "Not started yet."
        )
        return LessonMastery(lesson_id, state, 0.0, 0, 0, 0, reasons=(why,))

    state = "exploring"
    proficient_since: str | None = None
    for i in range(len(obs)):
        window = obs[max(0, i + 1 - config.window) : i + 1]
        score = weighted_score(window, config)
        distinct = len({o.item_id for o in obs[: i + 1]})
        patterns = repeated_tags(window, config)
        if state == "exploring" and i + 1 >= config.min_items_to_leave_exploring:
            state = "developing"
        if state == "developing":
            if (
                distinct >= config.proficient_min_items
                and score >= config.proficient_score
                and not patterns
            ):
                state, proficient_since = "proficient", obs[i].day
        elif state in ("proficient", "retained"):
            if score < config.demote_below:
                state, proficient_since = "developing", None
            elif (
                state == "proficient"
                and proficient_since
                and score >= config.proficient_score
                and obs[i].score >= config.retained_item_score
                and _days_between(proficient_since, obs[i].day) >= config.retained_gap_days
            ):
                state = "retained"  # still good on a later day: it has stuck

    window = obs[-config.window :]
    score = weighted_score(window, config)
    patterns = repeated_tags(window, config)
    hint_rate = sum(o.hints for o in window) / len(window)
    verdicts = []
    for o in window[-config.plan_window :]:
        item = items.get(o.item_id)
        if item and item.thinking and o.approach:
            chosen = next((a for a in item.thinking.approaches if a.id == o.approach), None)
            if chosen:
                verdicts.append(chosen.verdict)
    sound, wrong = verdicts.count("sound"), verdicts.count("wrong")
    times = sorted(o.time_ms for o in window if o.time_ms > 0)
    median = times[len(times) // 2] // 1000 if times else 0

    questions = len({o.item_id for o in obs})
    reasons = [f"{round(score * 100)}% on your recent questions ({questions} different so far)."]
    if patterns:
        reasons.append("The same mix-up came up more than once.")
    if hint_rate >= config.hint_heavy_rate:
        reasons.append("You used hints often. That is fine, and it counts for a little less.")
    if wrong >= 2:
        reasons.append("Your planned approach did not work in two or more questions.")
    if state in ("developing", "exploring"):
        reasons.append(
            "One wrong answer never lowers your level: it takes a pattern over several questions."
        )
    return LessonMastery(
        lesson_id=lesson_id,
        state=state,
        score=round(score, 3),
        questions=questions,
        observations=len(obs),
        sessions=len({o.session_id for o in obs}),
        repeated_tags=patterns,
        hint_rate=round(hint_rate, 2),
        plans_sound=sound,
        plans_wrong=wrong,
        median_seconds=median,
        reasons=tuple(reasons),
    )
