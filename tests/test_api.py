import json

from fastapi.testclient import TestClient

from app.features.curriculum.loader import get_square_numbers
from app.main import app

client = TestClient(app)


def test_public_practice_items_never_expose_answers_hints_or_solutions() -> None:
    body = client.get("/api/practice/items?group=squares").json()
    text = json.dumps(body)
    assert len(body["items"]) == 8
    for forbidden in ("answer", "solution", "hints", "misconception", "correct_option", "feedback"):
        assert forbidden not in text.replace("hint_count", "")


def test_lesson_endpoint_hides_answers_too() -> None:
    body = client.get("/api/lessons/squares").json()
    assert [s["id"] for s in body["stages"]][0] == "explore"
    assert "correct_option" not in json.dumps(body)


def test_check_hint_and_solution_flow() -> None:
    wrong = client.post("/api/practice/check", json={"item_id": "sq-p3", "response": "24"}).json()
    assert wrong["status"] == "incorrect" and wrong["misconception_tags"] == ["square_as_double"]
    right = client.post("/api/practice/check", json={"item_id": "sq-p3", "response": "144"}).json()
    assert right["status"] == "correct" and right["explanation"]
    hint = client.post("/api/practice/hint", json={"item_id": "sq-p3", "level": 1}).json()
    assert hint["level"] == 1 and hint["total"] == 3
    assert (
        client.post("/api/practice/hint", json={"item_id": "sq-p3", "level": 9}).status_code == 404
    )
    assert (
        "144" in client.post("/api/practice/solution", json={"item_id": "sq-p3"}).json()["solution"]
    )
    assert (
        client.post("/api/practice/check", json={"item_id": "nope", "response": "1"}).status_code
        == 404
    )


def test_lesson_transition_enforces_the_gate() -> None:
    state = client.get("/api/lessons/squares").json()["state"]["state"]
    blocked = client.post(
        "/api/lessons/transition", json={"state": state, "event": {"type": "next"}}
    )
    assert blocked.status_code == 409
    ev = {"type": "evidence", "key": "model_touched"}
    state = client.post("/api/lessons/transition", json={"state": state, "event": ev}).json()[
        "state"
    ]
    moved = client.post("/api/lessons/transition", json={"state": state, "event": {"type": "next"}})
    assert moved.json()["state"]["stage"] == "predict"


def test_tutor_endpoint_refuses_off_topic_and_labels_demo_mode() -> None:
    body = client.post(
        "/api/tutor", json={"message": "tell me a joke", "screen": "practice", "item_id": "sq-p3"}
    ).json()
    assert body["scope"] == "refused" and body["mode"] == "demo"
    ok = client.post(
        "/api/tutor",
        json={
            "message": "give me a hint",
            "screen": "practice",
            "item_id": "sq-p3",
            "hints_used": 1,
        },
    ).json()
    assert ok["scope"] == "in_scope" and "144" not in ok["reply"]


def test_report_endpoint() -> None:
    attempts = [
        {"session_id": "s1", "item_id": f"q{i}", "correct": i % 2 == 0, "attempt_no": 1,
         "ts": "2026-12-01T10:00:00Z"}
        for i in range(5)
    ]  # fmt: skip
    body = client.post("/api/report", json={"attempts": attempts}).json()
    assert len(body["points"]) == 1 and body["points"][0]["first_try_correct"] == 3


def test_practice_sets_and_class8_questions() -> None:
    sets = {s["id"]: s["count"] for s in client.get("/api/practice/sets").json()["sets"]}
    assert sets == {
        "squares": 8,
        "square-roots": 9,
        "prime-factors": 6,
        "pairing-roots": 7,
        "perfect-square-fix": 7,
        "estimating-roots": 7,
        "long-division": 8,
        "story-sums": 6,
        "patterns-shortcuts": 12,
        "cubes": 10,
        "exponents": 11,
    }
    assert client.get("/api/practice/items?group=nope").status_code == 404
    assert (
        client.get("/api/practice/items?group=patterns-shortcuts").status_code == 200
    )  # hidden from the set list
    pairing = client.get("/api/practice/items?group=pairing-roots").json()["items"]
    thinking = [i for i in pairing if i["thinking"]]
    assert thinking, "hard questions carry the 'how are you thinking' prompt"
    # Verdicts and replies must not be sent before the learner chooses.
    assert "verdict" not in json.dumps(thinking) and "response" not in json.dumps(thinking)


def test_a_class8_question_checks_and_flags_the_known_mix_up() -> None:
    wrong = client.post("/api/practice/check", json={"item_id": "sq-q9", "response": "1764"}).json()
    assert wrong["status"] == "incorrect" and wrong["misconception_tags"] == [
        "gave_multiplier_not_square"
    ]
    assert (
        client.post("/api/practice/check", json={"item_id": "sq-q9", "response": "7"}).json()[
            "status"
        ]
        == "correct"
    )
    decimal = client.post(
        "/api/practice/check", json={"item_id": "sq-q14", "response": "3.60"}
    ).json()
    assert decimal["status"] == "correct"


def test_idea_text_never_gives_the_answer_but_intuition_does() -> None:
    idea = client.post("/api/practice/explain", json={"item_id": "sq-q9", "kind": "idea"}).json()[
        "text"
    ]
    full = client.post(
        "/api/practice/explain", json={"item_id": "sq-q9", "kind": "intuition"}
    ).json()["text"]
    assert "1764" in full and len(idea) > 40


def test_chip_approach_returns_authored_feedback() -> None:
    body = client.post(
        "/api/practice/approach", json={"item_id": "sq-q8", "approach_id": "half"}
    ).json()
    assert body["verdict"] == "wrong" and body["source"] == "authored" and body["best_method"]
    assert (
        client.post(
            "/api/practice/approach", json={"item_id": "sq-q8", "approach_id": "zzz"}
        ).status_code
        == 404
    )
    typed = client.post(
        "/api/practice/approach", json={"item_id": "sq-q8", "text": "I will pair prime factors"}
    ).json()
    assert typed["source"] == "none"  # the demo tutor cannot review typed plans, and says so


def test_tutor_explains_negative_numbers_from_the_notes() -> None:
    body = client.post(
        "/api/tutor",
        json={"message": "how do I imagine -1 x -1", "screen": "practice", "item_id": "sq-p1"},
    ).json()
    assert body["scope"] == "in_scope" and "(−1) × (−1) = 1" in body["reply"]


def test_lessons_endpoint_lists_built_and_planned_lessons() -> None:
    body = client.get("/api/lessons").json()
    assert [item["id"] for item in body["lessons"]] == [
        "squares",
        "square-roots",
        "prime-factors",
        "pairing-roots",
        "perfect-square-fix",
        "estimating-roots",
        "long-division",
        "story-sums",
        "patterns-shortcuts",
        "cubes",
        "exponents",
    ]
    assert body["planned"] == []  # every lesson in this chapter is built
    assert client.get("/api/lessons/nope").status_code == 404


def test_every_lesson_endpoint_hides_answers() -> None:
    for lesson in client.get("/api/lessons").json()["lessons"]:
        body = client.get(f"/api/lessons/{lesson['id']}").json()
        text = json.dumps(body)
        assert "correct_option" not in text and '"answer"' not in text
        assert body["interactive"] and len(body["stages"]) == 6


def test_long_division_endpoint() -> None:
    body = client.get("/api/models/long-division?n=529").json()
    assert body["root"] == "23" and body["exact"] and len(body["steps"]) == 6
    assert client.get("/api/models/long-division?n=abc").status_code == 422
    assert client.get("/api/models/long-division?n=2&extra_pairs=2").json()["root"] == "1.41"


def _good(group: str, n: int, session: str = "s1") -> list[dict[str, object]]:
    pool = [
        i.id
        for i in get_square_numbers().concept.items
        if i.role == "practice" and i.group == group
    ]
    return [
        {"session_id": session, "item_id": pool[k % len(pool)], "correct": True, "attempt_no": 1,
         "hints_used": 0, "misconception_tags": [], "ts": f"2026-12-01T10:{k:02d}:00Z",
         "source": "practice", "group": group}
        for k in range(n)
    ]  # fmt: skip


def test_mastery_endpoint_gives_states_reasons_and_one_next_step() -> None:
    fresh = client.post("/api/mastery", json={"started": ["squares"]}).json()
    assert [m["state"] for m in fresh["lessons"]][:2] == ["exploring", "new"]
    assert fresh["next"]["lesson_id"] == "squares" and fresh["next"]["reason"]
    strong = client.post(
        "/api/mastery",
        json={"attempts": _good("squares", 6), "started": ["squares"], "completed": ["squares"]},
    ).json()
    squares = strong["lessons"][0]
    assert squares["state"] == "proficient" and squares["recommendation"]["kind"] == "harder"
    assert squares["reasons"] and squares["recommendation"]["href"] == "/practice?set=squares"
    assert strong["next"]["lesson_id"] == "square-roots"


def test_one_wrong_answer_does_not_change_the_state_through_the_api() -> None:
    attempts = _good("squares", 6)
    wrong = {**attempts[0], "item_id": "sq-p1", "correct": False, "session_id": "s2",
             "ts": "2026-12-02T10:00:00Z", "misconception_tags": ["square_as_double"]}  # fmt: skip
    body = client.post(
        "/api/mastery", json={"attempts": [*attempts, wrong], "started": ["squares"]}
    ).json()
    assert body["lessons"][0]["state"] == "proficient"


def test_practice_plan_depends_on_how_the_lesson_is_going() -> None:
    new = client.post("/api/practice/plan", json={"group": "squares"}).json()
    strong = client.post(
        "/api/practice/plan", json={"group": "squares", "attempts": _good("squares", 6)}
    ).json()
    assert new["strategy"] == "first_steps" and strong["strategy"] == "stretch"
    assert new["reason"] and strong["reason"] and new["items"] != strong["items"]
    for plan in (new, strong):
        text = json.dumps(plan)
        assert "correct_option" not in text and '"answer"' not in text
    assert client.post("/api/practice/plan", json={"group": "nope"}).status_code == 404


def test_plan_questions_can_be_reloaded_in_the_same_order() -> None:
    plan = client.post("/api/practice/plan", json={"group": "cubes"}).json()
    ids = [i["id"] for i in plan["items"]]
    again = client.get("/api/practice/items?ids=" + ",".join(ids)).json()
    assert [i["id"] for i in again["items"]] == ids
    assert client.get("/api/practice/items?ids=sq-predict-1").status_code == 404  # lesson item


def test_the_learning_curve_is_drawn_from_mastery() -> None:
    body = client.post("/api/report", json={"attempts": _good("squares", 6)}).json()
    point = body["points"][0]
    assert 0 < point["mastery"] <= 1 and point["state"] == "proficient"
    assert "strong" in body["report"]["headline"]


def test_the_tutor_accepts_what_it_needs_to_adjust_its_depth() -> None:
    reply = client.post(
        "/api/tutor",
        json={"message": "give me a hint", "screen": "practice", "item_id": "sq-p1",
              "learner": {"state": "developing", "repeated": ["n² as n × 2"], "hint_rate": 0.8}},
    ).json()  # fmt: skip
    assert reply["scope"] == "in_scope" and "small step" in reply["reply"]
    bad = client.post(
        "/api/tutor", json={"message": "hi", "screen": "practice", "learner": {"state": "genius"}}
    )
    assert bad.status_code == 422


def test_demo_tutor_does_not_talk_about_the_square_grid_in_other_lessons() -> None:
    for item_id in ("cb-q1", "ex-q1"):
        body = client.post(
            "/api/tutor",
            json={"message": "I'm not sure", "screen": "practice", "item_id": item_id},
        ).json()
        assert body["scope"] == "in_scope"
        assert "grid" not in body["reply"].lower() and "tiles" not in body["reply"].lower()
    for message in ("can you give me a clue", "where did I go wrong"):
        body = client.post(
            "/api/tutor", json={"message": message, "screen": "practice", "item_id": "ex-q1"}
        ).json()
        assert body["scope"] == "in_scope"
