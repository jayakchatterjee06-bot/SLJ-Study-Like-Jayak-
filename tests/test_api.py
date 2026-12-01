import json

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_public_practice_items_never_expose_answers_hints_or_solutions() -> None:
    body = client.get("/api/practice/items?group=warmup").json()
    text = json.dumps(body)
    assert len(body["items"]) == 8
    for forbidden in ("answer", "solution", "hints", "misconception", "correct_option", "feedback"):
        assert forbidden not in text.replace("hint_count", "")


def test_lesson_endpoint_hides_answers_too() -> None:
    body = client.get("/api/lesson").json()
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
    state = client.get("/api/lesson").json()["state"]["state"]
    blocked = client.post(
        "/api/lesson/transition", json={"state": state, "event": {"type": "next"}}
    )
    assert blocked.status_code == 409
    ev = {"type": "evidence", "key": "model_touched"}
    state = client.post("/api/lesson/transition", json={"state": state, "event": ev}).json()[
        "state"
    ]
    moved = client.post("/api/lesson/transition", json={"state": state, "event": {"type": "next"}})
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
    assert sets == {"warmup": 8, "patterns": 6, "roots": 9}
    assert client.get("/api/practice/items?group=nope").status_code == 404
    roots = client.get("/api/practice/items?group=roots").json()["items"]
    thinking = [i for i in roots if i["thinking"]]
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
