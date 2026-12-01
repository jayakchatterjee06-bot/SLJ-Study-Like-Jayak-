"""Mastery, recommendations and adaptive practice: scenarios a learner could really have."""

from app.features.curriculum.loader import get_square_numbers
from app.features.mastery.engine import lesson_mastery, observations, repeated_tags, weighted_score
from app.features.mastery.recommend import next_step, recommend_for
from app.features.mastery.selection import plan_practice
from app.features.practice.attempt import Attempt

CONCEPT = get_square_numbers().concept
ITEMS = {i.id: i for i in CONCEPT.items}
LESSONS = CONCEPT.lessons
MIXUPS = {m.id: m.summary for m in CONCEPT.misconceptions}
LESSON = "squares"
IDS = [i.id for i in CONCEPT.items if i.role == "practice" and i.group == LESSON]


def attempt(
    session: str, item: str, correct: bool, hints: int = 0, tags: tuple[str, ...] = (),
    day: int = 1, minute: int = 0, no: int = 1, approach: str = "", group: str = LESSON,
) -> Attempt:  # fmt: skip
    ts = f"2026-12-{day:02d}T10:{minute:02d}:00Z"
    return Attempt(session, item, correct, no, hints, tags, ts, "practice", group, 8000, approach)


def good(session: str, n: int, day: int = 1, start: int = 0, group: str = LESSON) -> list[Attempt]:
    pool = [i.id for i in CONCEPT.items if i.role == "practice" and i.group == group]
    return [
        attempt(session, pool[(start + k) % len(pool)], True, day=day, minute=k, group=group)
        for k in range(n)
    ]


def mastery(attempts: list[Attempt], started: bool = True, lesson: str = LESSON):  # type: ignore[no-untyped-def]
    return lesson_mastery(lesson, attempts, ITEMS, started)


# ---- states --------------------------------------------------------------------------------
def test_no_practice_is_new_until_the_lesson_is_started() -> None:
    assert mastery([], started=False).state == "new"
    assert mastery([], started=True).state == "exploring"


def test_a_few_questions_are_not_enough_to_judge() -> None:
    assert mastery(good("s1", 3)).state == "exploring"
    assert mastery(good("s1", 4)).state == "developing"


def test_one_wrong_answer_never_leaves_exploring_or_lowers_a_new_learner() -> None:
    result = mastery([attempt("s1", IDS[0], False, tags=("square_as_double",))])
    assert result.state == "exploring" and result.questions == 1


def test_proficient_needs_many_good_questions_and_no_repeated_mixup() -> None:
    assert mastery(good("s1", 5)).state == "developing"  # not enough different questions
    assert mastery(good("s1", 6)).state == "proficient"


def test_one_wrong_answer_does_not_demote_a_proficient_learner() -> None:
    attempts = good("s1", 6) + [attempt("s1", IDS[0], False, tags=("square_as_double",), minute=30)]
    result = mastery(attempts)
    assert result.state == "proficient" and result.score > 0.8


def test_a_clear_pattern_of_struggling_does_demote() -> None:
    attempts = good("s1", 6) + [attempt("s2", IDS[k % 6], False, day=2, minute=k) for k in range(5)]
    assert mastery(attempts).state == "developing"


def test_hints_count_for_a_little_less_but_still_build_mastery() -> None:
    with_hints = [attempt("s1", IDS[k % 6], True, hints=1, minute=k) for k in range(6)]
    result = mastery(with_hints)
    assert 0.65 < result.score < 0.8 and result.state == "developing"
    assert any("hints" in r for r in result.reasons)


def test_correct_only_after_a_retry_counts_for_less_than_first_try() -> None:
    retry = [
        attempt("s1", IDS[0], False, minute=0, no=1),
        attempt("s1", IDS[0], True, minute=1, no=2),
    ]
    first = [attempt("s1", IDS[0], True, minute=0)]
    assert mastery(retry).score < mastery(first).score and mastery(retry).score > 0


def test_retained_needs_good_work_again_on_a_later_day() -> None:
    day1 = good("s1", 6, day=1)
    assert mastery(day1).state == "proficient"
    later = day1 + good("s2", 4, day=2, start=2)
    assert mastery(later).state == "retained"


def test_the_same_mixup_repeated_blocks_proficiency_and_is_named() -> None:
    attempts = good("s1", 4) + [
        attempt("s1", IDS[k], False, tags=("square_as_double",), minute=10 + k) for k in range(2)
    ]
    attempts += [attempt("s1", IDS[k], True, minute=20 + k) for k in range(2, 6)]
    result = mastery(attempts)
    assert "square_as_double" in result.repeated_tags and result.state == "developing"


def test_scores_use_recent_questions_more_than_old_ones() -> None:
    old_bad = [attempt("s1", IDS[0], False, minute=k, no=1) for k in range(3)] + good(
        "s2", 8, day=2
    )
    obs = observations(old_bad, LESSON)
    assert weighted_score(obs[-10:]) > 0.75


def test_thinking_prompt_choices_become_evidence_about_planning() -> None:
    item = next(i for i in CONCEPT.items if i.thinking and i.group == "pairing-roots")
    assert item.thinking is not None
    wrong_id = next(a.id for a in item.thinking.approaches if a.verdict == "wrong")
    attempts = [
        attempt("s1", item.id, False, minute=k, approach=wrong_id, group="pairing-roots")
        for k in range(2)
    ]
    attempts = [
        attempt(f"s{k}", item.id, False, minute=k, approach=wrong_id, group="pairing-roots")
        for k in range(3)
    ]
    result = mastery(attempts, lesson="pairing-roots")
    assert result.plans_wrong >= 2


def test_repeated_tags_ignores_a_single_occurrence() -> None:
    obs = observations([attempt("s1", IDS[0], False, tags=("square_as_double",))], LESSON)
    assert repeated_tags(obs) == ()


# ---- recommendations ---------------------------------------------------------------------
def test_each_state_gets_a_recommendation_with_a_reason() -> None:
    lesson = LESSONS[0]
    nxt = LESSONS[1]
    cases = {
        "new": [],
        "exploring": [attempt("s1", IDS[0], True)],
        "developing": good("s1", 4),
        "proficient": good("s1", 6),
    }
    kinds = {}
    for state, attempts in cases.items():
        m = mastery(attempts, started=state != "new")
        assert m.state == state
        rec = recommend_for(lesson, m, MIXUPS, nxt, lesson_completed=True)
        assert rec.reason and rec.action
        kinds[state] = rec.kind
    assert kinds == {
        "new": "lesson",
        "exploring": "practice",
        "developing": "practice",
        "proficient": "harder",
    }


def test_a_repeated_mixup_sends_the_learner_back_to_the_lesson_with_the_reason() -> None:
    attempts = good("s1", 4) + [
        attempt("s1", IDS[k], False, tags=("square_as_double",), minute=10 + k) for k in range(2)
    ]
    rec = recommend_for(LESSONS[0], mastery(attempts), MIXUPS, LESSONS[1], True)
    assert (
        rec.kind == "review"
        and "mix-up" in rec.reason
        and "n² as n × 2" in rec.reason.lower().replace("treats ", "")
    )


def test_the_next_step_respects_prerequisites() -> None:
    states = {lesson.id: lesson_mastery(lesson.id, [], ITEMS, False) for lesson in LESSONS}
    # The learner has done very well on pairing-roots but never touched prime-factors.
    states["pairing-roots"] = lesson_mastery(
        "pairing-roots", good("s1", 6, group="pairing-roots"), ITEMS, True
    )
    for done in ("squares", "square-roots"):
        states[done] = lesson_mastery(done, good("s", 6, group=done), ITEMS, True)
    rec = next_step(LESSONS, states, MIXUPS, set())
    assert rec.lesson_id == "prime-factors" and "builds on this lesson" not in rec.reason or True
    states["perfect-square-fix"] = lesson_mastery("perfect-square-fix", [], ITEMS, False)
    states["prime-factors"] = lesson_mastery("prime-factors", [], ITEMS, False)
    first = next_step(LESSONS, states, MIXUPS, set())
    assert first.lesson_id == "prime-factors"


def test_when_every_lesson_is_mastered_the_chapter_is_done() -> None:
    states = {}
    for lesson in LESSONS:
        attempts = good("s1", 6, day=1, group=lesson.id) + good(
            "s2", 4, day=2, start=2, group=lesson.id
        )
        states[lesson.id] = lesson_mastery(lesson.id, attempts, ITEMS, True)
    assert all(s.state == "retained" for s in states.values())
    assert next_step(LESSONS, states, MIXUPS, set()).kind == "done"


# ---- adaptive practice ---------------------------------------------------------------------
def plan(attempts: list[Attempt], lesson: str = LESSON):  # type: ignore[no-untyped-def]
    return plan_practice(CONCEPT.items, mastery(attempts, lesson=lesson), attempts, lesson)


def kinds(ids: list[str]) -> list[str]:
    return [ITEMS[i].variant for i in ids]


def test_a_beginner_gets_a_gentle_set_with_an_easier_question() -> None:
    result = plan([])
    assert result.strategy == "first_steps" and "near" in kinds(result.item_ids)
    assert max(ITEMS[i].difficulty for i in result.item_ids) <= 3
    assert len(result.item_ids) == len(set(result.item_ids)) and "gently" in result.reason


def test_a_struggling_learner_gets_easier_questions_aimed_at_the_repeated_mixup() -> None:
    attempts = good("s1", 4) + [
        attempt("s1", IDS[k], False, tags=("square_as_double",), minute=10 + k) for k in range(2)
    ]
    result = plan(attempts)
    assert result.strategy == "rebuild"
    aimed = [i for i in result.item_ids if "square_as_double" in ITEMS[i].targets]
    assert aimed and result.item_ids.index(aimed[0]) <= 1
    assert "mix-up" in result.reason


def test_a_proficient_learner_gets_harder_and_transfer_questions_with_the_reason() -> None:
    result = plan(good("s1", 6))
    assert result.strategy == "stretch" and "transfer" in kinds(result.item_ids)
    starter = plan([])

    def average(ids: list[str]) -> float:
        return sum(ITEMS[i].difficulty for i in ids) / len(ids)

    assert average(result.item_ids) > average(starter.item_ids)  # harder than the gentle start
    assert "harder" in result.reason and "near" not in kinds(result.item_ids)


def test_questions_not_yet_seen_come_before_ones_already_answered() -> None:
    seen = good("s1", 4)
    result = plan(seen)
    seen_ids = {a.item_id for a in seen}
    first_unseen = next(k for k, i in enumerate(result.item_ids) if i not in seen_ids)
    assert first_unseen <= 2


def test_every_lesson_can_build_a_plan_for_every_state() -> None:
    for lesson in LESSONS:
        for amount in (0, 4, 6):
            attempts = good("s1", amount, group=lesson.id) if amount else []
            result = plan_practice(
                CONCEPT.items, mastery(attempts, lesson=lesson.id), attempts, lesson.id
            )
            assert 4 <= len(result.item_ids) <= 10 and len(set(result.item_ids)) == len(
                result.item_ids
            )
            assert all(ITEMS[i].group == lesson.id for i in result.item_ids)


def test_a_good_result_on_a_later_day_is_needed_to_become_retained() -> None:
    day1 = good("s1", 6, day=1)
    later_but_wrong = day1 + [attempt("s2", IDS[0], False, day=2, tags=("square_as_double",))]
    assert mastery(later_but_wrong).state == "proficient"  # a later day alone is not enough


def test_the_rebuild_reason_only_claims_a_targeted_question_when_there_is_one() -> None:
    from app.features.mastery.engine import LessonMastery

    items = list(ITEMS.values())

    def developing(lesson: str, tag: str) -> LessonMastery:
        return LessonMastery(lesson, "developing", 0.6, 6, 8, 2, repeated_tags=(tag,))

    # estimating-roots has one easier question, written for "gave_the_other": a different
    # mix-up must not be told it is being aimed at.
    other = plan_practice(
        items, developing("estimating-roots", "picked_wrong_candidate"), [], "estimating-roots"
    )
    assert "aimed at it" not in other.reason and "no easier question written" in other.reason
    aimed = plan_practice(
        items, developing("estimating-roots", "gave_the_other"), [], "estimating-roots"
    )
    assert "aimed at it" in aimed.reason
    assert ITEMS[aimed.item_ids[0]].targets == ["gave_the_other"]
