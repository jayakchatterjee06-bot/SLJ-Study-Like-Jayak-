"""Phase 4: trap questions (F07) and flawed questions (F08)."""

import json
from typing import Any

from fastapi.testclient import TestClient

from app.features.curriculum.loader import get_square_numbers
from app.features.mastery.engine import lesson_mastery
from app.features.mastery.selection import plan_practice
from app.features.practice.attempt import Attempt
from app.features.practice.checker import check_answer
from app.main import app

client = TestClient(app)
CONCEPT = get_square_numbers().concept
ITEMS = {i.id: i for i in CONCEPT.items}
FLAWED = [i for i in CONCEPT.items if i.variant == "flawed"]
TRAPS = [i for i in CONCEPT.items if i.variant == "trap"]
LESSONS = [lesson.id for lesson in CONCEPT.lessons]


def attempt(
    item_id: str, session: str, day: int, group: str, source: str = "practice", correct: bool = True
) -> Attempt:
    ts = f"2026-12-{day:02d}T10:00:00"
    return Attempt(session, item_id, correct, 1, 0, (), ts, source, group)


def good_session(group: str, session: str, day: int, n: int = 6) -> list[Attempt]:
    pool = [i.id for i in CONCEPT.items if i.group == group and i.variant == "core"]
    return [attempt(pool[k % len(pool)], session, day, group) for k in range(n)]


def plan_for(group: str, attempts: list[Attempt]):  # type: ignore[no-untyped-def]
    state = lesson_mastery(group, attempts, ITEMS, True)
    return plan_practice(CONCEPT.items, state, attempts, group)


# ---- the content ---------------------------------------------------------------------------
def test_most_lessons_have_a_trap_and_a_flawed_question() -> None:
    assert {i.group for i in TRAPS} == set(LESSONS)
    assert len({i.group for i in FLAWED}) >= 9


def test_every_trap_is_built_around_the_mix_up_it_names() -> None:
    for item in TRAPS:
        tags = {rule.tag for rule in item.misconceptions}
        assert item.targets and set(item.targets) == tags, item.id
        for rule in item.misconceptions:
            for wrong in rule.wrong_answers():
                result = check_answer(item, str(wrong))
                assert result.status == "incorrect" and rule.tag in result.misconception_tags
                assert result.feedback and "×" in result.feedback or result.feedback, item.id


def test_flawed_questions_can_be_answered_and_always_carry_a_thinking_prompt() -> None:
    for item in FLAWED:
        assert item.type == "numeric" and item.flaw and item.thinking, item.id
        assert item.flaw.catch and item.flaw.repair
        assert any(a.notices_flaw for a in item.thinking.approaches)
        # The way in must look like any other numeric question.
        body = client.get(f"/api/practice/items?ids={item.id}").json()["items"][0]
        text = json.dumps(body)
        for secret in ("flaw", "catch", "repair", "trap", "variant", "notices"):
            assert secret not in text, (item.id, secret)


def test_hints_on_flawed_questions_never_give_the_catch_away() -> None:
    for item in FLAWED:
        text = " ".join(item.hints).lower()
        assert not any(w in text for w in ("flaw", "wrong", "impossible", "cannot", "invalid"))


# ---- answering a flawed question -----------------------------------------------------------
def test_answering_a_flawed_question_reveals_the_catch_without_marking_it_wrong() -> None:
    body = client.post("/api/practice/check", json={"item_id": "sq-f1", "response": "49"}).json()
    assert body["status"] == "flawed" and body["matches_naive"] is True
    assert "negative" in body["reveal"]["catch"] and body["reveal"]["illustration"]
    other = client.post("/api/practice/check", json={"item_id": "sq-f1", "response": "14"}).json()
    assert other["status"] == "flawed" and other["matches_naive"] is False
    bad = client.post("/api/practice/check", json={"item_id": "sq-f1", "response": "abc"}).json()
    assert bad["status"] == "invalid"


def test_the_reveal_is_only_for_flawed_questions() -> None:
    assert client.post("/api/practice/reveal", json={"item_id": "sq-f1"}).status_code == 200
    assert client.post("/api/practice/reveal", json={"item_id": "sq-p3"}).status_code == 404


# ---- the flag button -----------------------------------------------------------------------
def test_flagging_a_flawed_question_earns_spotted_and_a_valid_one_costs_nothing() -> None:
    flawed = client.post("/api/practice/flag", json={"item_id": "sq-f1"}).json()
    assert flawed["flawed"] is True and flawed["reveal"]["catch"]
    fine = client.post("/api/practice/flag", json={"item_id": "sq-p3"}).json()
    assert fine["flawed"] is False and "fine" in fine["title"].lower() and "reveal" not in fine
    assert client.post("/api/practice/flag", json={"item_id": "nope"}).status_code == 404


# ---- the thinking prompt before a flawed question ------------------------------------------
def test_choosing_the_noticing_option_counts_as_spotting_it() -> None:
    notice = client.post(
        "/api/practice/approach", json={"item_id": "sq-f1", "approach_id": "notice"}
    )
    assert notice.json()["spotted"] is True and notice.json()["reveal"]["catch"]
    plan = client.post("/api/practice/approach", json={"item_id": "sq-f1", "approach_id": "plan"})
    assert "spotted" not in plan.json() and "reveal" not in plan.json()
    assert "negative" not in json.dumps(plan.json()).lower()


def test_a_typed_thought_that_names_the_catch_is_recognised() -> None:
    def thought(text: str) -> dict[str, Any]:
        reply: dict[str, Any] = client.post(
            "/api/practice/approach", json={"item_id": "sq-f1", "text": text}
        ).json()
        return reply

    assert thought("a side can't be negative")["spotted"] is True
    assert thought("hmm, something is wrong with this question")["spotted"] is True
    plain = thought("I will multiply 7 by 7")
    assert "spotted" not in plain and plain["verdict"] == "unclear"


# ---- trap feedback -------------------------------------------------------------------------
def test_a_trap_names_the_exact_wrong_step_and_explains_the_trap_after_resolving() -> None:
    wrong = client.post("/api/practice/check", json={"item_id": "sq-tr1", "response": "30"}).json()
    assert wrong["misconception_tags"] == ["double_counted_corner"]
    assert "corner" in wrong["feedback"] and "15 + 15" in wrong["feedback"]
    idea = client.post("/api/practice/explain", json={"item_id": "sq-tr1", "kind": "idea"}).json()
    full = client.post(
        "/api/practice/explain", json={"item_id": "sq-tr1", "kind": "intuition"}
    ).json()
    assert "trap_note" not in idea and "corner" in full["trap_note"]


# ---- mixing rules: occasional, never constant ----------------------------------------------
def test_a_new_learner_gets_neither_traps_nor_flawed_questions() -> None:
    for lesson in LESSONS:
        plan = plan_for(lesson, [])
        assert not [i for i in plan.item_ids if ITEMS[i].variant in ("trap", "flawed")]


def test_later_sets_have_at_most_one_trap_and_one_flawed_question_in_the_middle() -> None:
    attempts = good_session("squares", "s1", 1) + good_session("squares", "s2", 2)
    plan = plan_for("squares", attempts)
    variants = [ITEMS[i].variant for i in plan.item_ids]
    assert variants.count("flawed") == 1 and variants.count("trap") <= 1
    position = variants.index("flawed")
    assert 0 < position < len(variants) - 1  # never first, never last


def test_a_trap_is_not_repeated_in_two_sessions_in_a_row() -> None:
    first = good_session("squares", "s1", 1)
    with_trap = [*first, attempt("sq-tr1", "s2", 2, "squares")]
    assert "sq-tr1" not in plan_for("squares", with_trap).item_ids
    assert "sq-tr1" in plan_for("squares", first + good_session("squares", "s2", 2)).item_ids


def test_a_flawed_question_comes_back_only_after_two_more_sessions() -> None:
    base = good_session("squares", "s1", 1) + [attempt("sq-f1", "s1", 1, "squares", "flawed")]
    one_more = [*base, *good_session("squares", "s2", 2)]
    two_more = [*one_more, *good_session("squares", "s3", 3)]
    assert not [i for i in plan_for("squares", one_more).item_ids if ITEMS[i].variant == "flawed"]
    assert [i for i in plan_for("squares", two_more).item_ids if ITEMS[i].variant == "flawed"]


def test_plan_questions_are_not_listed_in_the_fixed_sets() -> None:
    sets = {s["id"]: s["count"] for s in client.get("/api/practice/sets").json()["sets"]}
    assert sets["squares"] == 8  # traps and flawed questions are not counted
    fixed = client.get("/api/practice/items?group=squares").json()["items"]
    assert not {i["id"] for i in fixed} & {"sq-tr1", "sq-f1"}


# ---- flawed questions never count against the learner --------------------------------------
def test_flawed_attempts_are_ignored_by_mastery_and_the_curve() -> None:
    base = good_session("squares", "s1", 1)
    extra = [attempt("sq-f1", "s1", 1, "squares", "flawed", correct=False)]
    assert lesson_mastery("squares", base, ITEMS, True) == lesson_mastery(
        "squares", base + extra, ITEMS, True
    )


def test_report_counts_hidden_catches_met_and_spotted() -> None:
    def row(item: str, source: str, correct: bool) -> dict[str, object]:
        return {"session_id": "s1", "item_id": item, "correct": correct, "attempt_no": 1,
                "ts": "2026-12-01T10:00:00Z", "source": source, "group": "squares"}  # fmt: skip

    body = client.post(
        "/api/report",
        json={"attempts": [row("sq-f1", "spot", True), row("sr-f1", "flawed", False)]},
    ).json()
    assert body["catches"] == {"met": 2, "spotted": 1}
    assert client.post("/api/report", json={"attempts": []}).json()["catches"] == {
        "met": 0,
        "spotted": 0,
    }


# ---- the tutor never gives a flawed question away ------------------------------------------
def test_the_tutor_answers_is_this_question_wrong_the_same_way_for_every_question() -> None:
    replies = set()
    for item in ("sq-f1", "sq-p3"):
        body = client.post(
            "/api/tutor",
            json={"message": "is this question wrong?", "screen": "practice", "item_id": item},
        ).json()
        assert body["scope"] == "in_scope"
        replies.add(body["reply"])
    assert len(replies) == 1 and "Something's wrong with this question" in replies.pop()
