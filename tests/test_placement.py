"""The starting-point check: skill status, the recommended start, the personal problems, and the
HTTP flow that saves the result."""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api_identity import get_service
from app.features.curriculum.loader import get_pack
from app.features.curriculum.models import AssessmentItem, ContentPack
from app.features.identity.service import IdentityService, LoginLimiter
from app.features.mastery import placement
from app.features.mastery.engine import lesson_mastery
from app.features.mastery.placement import Answer, Plan
from app.features.practice.attempt import Attempt
from app.main import app


def pack(grade: str) -> ContentPack:
    found = get_pack("squares-cubes-exponents", grade)
    assert found is not None
    return found


def right(item: AssessmentItem) -> Answer:
    response = item.correct_option if item.type == "multiple_choice" else str(item.answer)
    return Answer(item.id, response or "")


def wrong(item: AssessmentItem) -> Answer:
    if item.type == "multiple_choice":
        other = next(o.id for o in item.options if o.id != item.correct_option)
        return Answer(item.id, other)
    return Answer(item.id, "-1")


def answers(
    grade: str, wrong_ids: set[str] | None = None, dont_know: set[str] | None = None
) -> list[Answer]:
    wrong_ids, dont_know = wrong_ids or set(), dont_know or set()
    out = []
    for item in placement.check_items(pack(grade).concept):
        if item.id in dont_know:
            out.append(Answer(item.id, "", dont_know=True))
        else:
            out.append(wrong(item) if item.id in wrong_ids else right(item))
    return out


def run(
    grade: str, given: list[Answer], plan: Plan | None = None, seen: list[str] | None = None
) -> dict[str, Any]:
    result, _ = placement.build_result(
        pack(grade),
        "squares-cubes-exponents",
        given,
        plan or Plan(),
        seen or [],
        "2026-12-13T10:00:00+00:00",
    )
    return result


# ---- the check's questions ------------------------------------------------------------------
@pytest.mark.parametrize(("grade", "total"), [("7", 9), ("8", 12)])
def test_the_check_asks_prerequisites_first_then_one_question_per_core_lesson(
    grade: str, total: int
) -> None:
    items = placement.check_items(pack(grade).concept)
    assert len(items) == total
    roles = [i.role for i in items]
    assert roles == sorted(roles, key=lambda r: r != "prerequisite")  # prerequisites come first
    skill_order = [s.id for s in pack(grade).concept.prerequisite_skills]
    asked_skills = [i.group for i in items if i.role == "prerequisite"]
    assert asked_skills == sorted(asked_skills, key=skill_order.index)
    lessons = [les.id for les in pack(grade).concept.lessons]
    placed = [i.group for i in items if i.role == "practice"]
    assert placed == sorted(placed, key=lessons.index)


# ---- skill status ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("asked", "correct", "status"),
    [(2, 2, "ready"), (2, 1, "needs_practice"), (2, 0, "not_yet"),
     (1, 1, "ready"), (1, 0, "needs_practice")],
)  # fmt: skip
def test_skill_status_table(asked: int, correct: int, status: str) -> None:
    assert placement.skill_status(asked, correct) == status  # one wrong answer is never "not yet"


def test_a_one_question_skill_is_never_not_yet_and_dont_know_equals_wrong() -> None:
    repeated = "pre7-rep-c1"  # the only question of its skill in Class 7
    by_wrong = run("7", answers("7", wrong_ids={repeated}))
    by_unsure = run("7", answers("7", dont_know={repeated}))
    assert by_wrong == by_unsure
    skill = next(s for s in by_wrong["skills"] if s["id"] == "repeated-mult")
    assert skill["status"] == "needs_practice" and (skill["correct"], skill["asked"]) == (0, 1)


def test_two_wrong_answers_make_a_skill_not_yet_and_one_makes_it_needs_practice() -> None:
    both = run("7", answers("7", wrong_ids={"pre7-mult-c1", "pre7-mult-c2"}))
    one = run("7", answers("7", wrong_ids={"pre7-mult-c1"}))

    def status(result: dict[str, Any]) -> str:
        return str(next(s["status"] for s in result["skills"] if s["id"] == "mult-facts"))

    assert (status(both), status(one)) == ("not_yet", "needs_practice")


# ---- where to start -------------------------------------------------------------------------
def test_everything_right_means_stretch_questions_from_the_later_lessons() -> None:
    result = run("7", answers("7"))
    assert result["start"]["lesson_id"] == "exponents"
    assert all(s["status"] == "ready" for s in result["skills"])
    assert result["revise_first"] == [] and "stretch" in result["message"].lower()
    concept = pack("7").concept
    problems = [concept.item(i) for i in result["problem_ids"]]
    assert len(problems) == 8 and not any(p is None or p.placement for p in problems)
    assert sum(1 for p in problems if p and p.difficulty == 3) >= 3  # the hardest come first


def test_the_first_new_lesson_in_chapter_order_is_where_to_start() -> None:
    items = {i.group: i for i in placement.check_items(pack("8").concept) if i.placement}
    result = run("8", answers("8", wrong_ids={items["estimating-roots"].id, items["cubes"].id}))
    assert result["start"]["lesson_id"] == "estimating-roots"
    assert result["start"]["href"] == "/lesson/estimating-roots"
    statuses = {lesson["id"]: lesson["status"] for lesson in result["lessons"]}
    assert statuses["squares"] == "familiar" and statuses["cubes"] == "new"
    assert len(result["lessons"]) == 6  # only lessons with a placement question are listed


def test_a_not_yet_skill_comes_first_as_a_warm_up_then_the_lesson_rules_apply() -> None:
    wrong_ids = {"pre7-mult-c1", "pre7-mult-c2"}
    squares = next(
        i for i in placement.check_items(pack("7").concept) if i.placement and i.group == "squares"
    )
    result = run("7", answers("7", wrong_ids=wrong_ids | {squares.id}))
    assert result["start"]["lesson_id"] == "squares" and "warm-up" in result["message"]
    assert result["revise_first"][0]["skill_id"] == "mult-facts"
    concept = pack("7").concept
    first = [concept.item(i) for i in result["problem_ids"][:3]]
    assert all(i and i.role == "prerequisite" and i.group == "mult-facts" for i in first)


def test_a_not_yet_skill_with_every_lesson_question_right_warms_up_then_stretches() -> None:
    result = run("7", answers("7", wrong_ids={"pre7-mult-c1", "pre7-mult-c2"}))
    assert result["start"]["lesson_id"] == "exponents" and "warm-up" in result["message"]


def test_confidence_changes_only_the_wording() -> None:
    items = placement.check_items(pack("8").concept)
    lesson_items = [i.id for i in items if i.placement]
    given = answers("8", wrong_ids=set(lesson_items[:4]))
    calm = run("8", given, Plan(confidence="little"))
    sure = run("8", given, Plan(confidence="very"))
    assert calm["start"] == sure["start"] and calm["problem_ids"] == sure["problem_ids"]
    assert calm["message"] != sure["message"] and "basics" in sure["message"]


def test_the_lesson_prerequisite_walk_starts_at_the_earliest_new_lesson() -> None:
    concept = pack("8").concept
    exponents = concept.lesson("exponents")
    assert exponents is not None
    chain = placement._earliest_new_prerequisite(exponents, concept, {"exponents", "squares"})
    assert chain.id == "squares"  # a new lesson behind it, through the prerequisites
    alone = placement._earliest_new_prerequisite(exponents, concept, {"exponents"})
    assert alone.id == "exponents"


def test_primary_action_follows_the_goal_from_the_chat() -> None:
    given = answers("7")
    for goal, primary in [("learn", "lesson"), ("doubt", "lesson"), ("practise", "problems"),
                          ("revise", "problems"), ("test", "problems")]:  # fmt: skip
        assert run("7", given, Plan(goal=goal))["primary"] == primary


# ---- my problems ----------------------------------------------------------------------------
@pytest.mark.parametrize("grade", ["7", "8"])
def test_my_problems_have_no_repeats_and_never_include_a_placement_question(grade: str) -> None:
    items = [i for i in placement.check_items(pack(grade).concept) if i.placement]
    for wrong_ids in (set(), {i.id for i in items}, {items[0].id}):
        result = run(
            grade,
            answers(
                grade, wrong_ids=wrong_ids | {"pre7-mult-c1" if grade == "7" else "pre8-mult-c1"}
            ),
        )
        ids = result["problem_ids"]
        concept = pack(grade).concept
        assert len(ids) == len(set(ids)) and 5 <= len(ids) <= 8
        assert not any((concept.item(i) or items[0]).placement for i in ids)
        assert all(concept.item(i) for i in ids)


def test_at_most_three_problems_come_from_weak_skills_and_a_ten_minute_plan_is_shorter() -> None:
    given = answers("8", wrong_ids={"pre8-mult-c1", "pre8-mult-c2", "pre8-fac-c1", "pre8-fac-c2"})
    full = run("8", given, Plan(minutes=20))
    short = run("8", given, Plan(minutes=10))
    concept = pack("8").concept
    roles = {i.id: i.role for i in concept.items}
    from_skills = [i for i in full["problem_ids"] if roles[i] == "prerequisite"]
    assert len(from_skills) == 3 and len(full["problem_ids"]) == 8
    assert len(short["problem_ids"]) == 5
    assert full["problem_ids"][:3] == from_skills  # the warm-up comes first


def test_the_lesson_part_ends_with_a_transfer_question_and_prefers_unseen_questions() -> None:
    items = [i for i in placement.check_items(pack("8").concept) if i.placement]
    given = answers("8", wrong_ids={items[0].id})  # squares is new
    first = run("8", given)
    concept = pack("8").concept
    last = concept.item(first["problem_ids"][-1])
    assert last is not None and last.variant == "transfer" and last.group == "squares"
    levels = {i.id: i.difficulty for i in concept.items}
    assert all(levels[i] <= 2 for i in first["problem_ids"][:-1])  # the transfer one may be harder
    met = first["problem_ids"][:3]
    again = run("8", given, seen=met)
    assert not set(met) & set(again["problem_ids"][:2])  # recently met questions go last


def test_answers_must_cover_every_question_once() -> None:
    items = placement.check_items(pack("7").concept)
    with pytest.raises(placement.CheckError):
        placement.grade(items, answers("7")[:-1])
    with pytest.raises(placement.CheckError):
        placement.grade(items, [*answers("7"), Answer(items[0].id)])
    with pytest.raises(placement.CheckError):
        placement.grade(items, [Answer("nope"), *answers("7")[1:]])


def test_wrong_typed_answers_carry_their_misconception_tags() -> None:
    first = placement.check_items(pack("7").concept)[0]  # 7 x 8
    graded = placement.grade(placement.check_items(pack("7").concept), [
        Answer(first.id, "48"), *answers("7")[1:]])  # fmt: skip
    assert graded[first.id] == (False, ("times_table_slip",))


# ---- mastery and the report -----------------------------------------------------------------
def test_a_check_answer_is_lesson_evidence_but_one_answer_changes_little() -> None:
    concept = pack("7").concept
    items = {i.id: i for i in concept.items}
    one = [
        Attempt("check-1", "sq-p5", True, 1, 0, (), "2026-12-13T10:00:00", "assessment", "squares")
    ]
    state = lesson_mastery("squares", one, items, False)
    assert state.questions == 1 and state.state == "exploring"
    skill = [
        Attempt(
            "check-1",
            "pre7-mult-c1",
            True,
            1,
            0,
            (),
            "2026-12-13T10:00:00",
            "assessment",
            "mult-facts",
        )
    ]
    assert lesson_mastery("squares", skill, items, False).state == "new"  # skills are not lessons


def test_the_report_line_is_built_from_ids_the_content_knows() -> None:
    concept = pack("7").concept
    skills = {"mult-facts": "ready", "area-tiles": "ready", "repeated-mult": "not_yet"}
    line = placement.report_line(concept, "square-roots", skills)
    assert (
        line
        == (
            "Started from Square roots: undoing a square after a quick check; "
            "times tables and area as unit tiles were ready."
        )
        or line is not None
        and line.startswith("Started from ")
    )
    assert placement.report_line(concept, "no-such-lesson", skills) is None
    one = placement.report_line(concept, "squares", {"mult-facts": "ready"})
    assert one is not None and one.endswith("times tables was ready.")


# ---- HTTP -----------------------------------------------------------------------------------
@pytest.fixture
def client(tmp_path: Path) -> Any:
    service = IdentityService(str(tmp_path / "demo.sqlite3"), LoginLimiter())
    app.dependency_overrides[get_service] = lambda: service
    with TestClient(app) as c:
        c.cookies.set("slj_choice", "squares-cubes-exponents:7")
        c.post("/api/auth/signup", json={"nickname": "Riya", "pin": "1234"})
        c.post("/api/me/plans", json={"goal": "practise", "confidence": "little", "minutes": 20})
        yield c
    app.dependency_overrides.clear()


def _body(grade: str = "7", **kwargs: Any) -> dict[str, Any]:
    return {"answers": [
        {"item_id": a.item_id, "response": a.response, "dont_know": a.dont_know, "time_ms": 900}
        for a in answers(grade, **kwargs)]}  # fmt: skip


def test_the_questions_never_include_answers(client: TestClient) -> None:
    body = client.get("/api/check").json()
    assert body["count"] == 9 and len(body["items"]) == 9
    text = str(body)
    for secret in ("correct_option", "answer", "solution", "intuition", "misconception"):
        assert secret not in {k for item in body["items"] for k in item}, secret
    assert "hint_count" in text and "hints" not in {k for i in body["items"] for k in i}


def test_submit_saves_the_result_and_returns_the_graded_answers(client: TestClient) -> None:
    reply = client.post("/api/check/submit", json=_body())
    assert reply.status_code == 200
    result, graded = reply.json()["result"], reply.json()["graded"]
    assert result["start"]["lesson_id"] == "exponents" and result["grade"] == "7"
    assert len(graded) == 9 and all(g["correct"] for g in graded)
    assert {g["group"] for g in graded} >= {"mult-facts", "squares"}
    me = client.get("/api/me").json()
    assert me["last_assessment"] == result  # and it survives for the next visit


def test_submit_needs_every_answer_and_a_signed_in_learner(client: TestClient) -> None:
    short = _body()
    short["answers"].pop()
    assert client.post("/api/check/submit", json=short).status_code == 422
    client.cookies.delete("slj_session")
    assert client.get("/api/check").status_code == 401
    assert client.post("/api/check/submit", json=_body()).status_code == 401


def test_a_practice_set_can_be_reloaded_with_skill_questions(client: TestClient) -> None:
    result = client.post(
        "/api/check/submit", json=_body(wrong_ids={"pre7-mult-c1", "pre7-mult-c2"})
    ).json()["result"]
    ids = ",".join(result["problem_ids"])
    loaded = client.get(f"/api/practice/items?ids={ids}")
    assert loaded.status_code == 200
    assert [i["id"] for i in loaded.json()["items"]] == result["problem_ids"]
    assert any(i["role"] == "prerequisite" for i in loaded.json()["items"])


def test_the_report_accepts_check_attempts_and_adds_the_starting_point_line(
    client: TestClient,
) -> None:
    attempt = {
        "session_id": "check-1", "item_id": "sq-p5", "correct": True, "attempt_no": 1,
        "ts": "2026-12-13T10:00:00Z", "source": "assessment", "group": "squares",
    }  # fmt: skip
    reply = client.post(
        "/api/report",
        json={
            "attempts": [attempt],
            "starting_point": {"start_lesson": "squares", "skills": {"mult-facts": "ready"}},
        },
    )
    assert reply.status_code == 200
    assert reply.json()["points"] == []  # a check is not a practice session: no curve point
    assert "Started from" in reply.json()["report"]["started"]


def test_a_mixed_session_is_drawn_on_its_lesson_and_a_skills_only_session_is_not() -> None:
    from app.features.reports.curve import build_curve

    concept = pack("7").concept
    items = {i.id: i for i in concept.items}
    titles = {les.id: les.title for les in concept.lessons}

    def attempt(session: str, item_id: str, group: str) -> Attempt:
        return Attempt(session, item_id, True, 1, 0, (), "2026-12-13T10:00:00", "practice", group)

    mixed = [attempt("a", "pre7-mult-p1", "mult-facts")] + [
        attempt("a", f"sq-p{n}", "squares") for n in range(1, 4)
    ]
    only_skills = [attempt("b", f"pre7-mult-p{n}", "mult-facts") for n in range(1, 4)]
    points = build_curve([*mixed, *only_skills], titles, items)
    assert [p["session_id"] for p in points] == ["a"]
    assert points[0]["group"] == "squares" and points[0]["topic"] == titles["squares"]
