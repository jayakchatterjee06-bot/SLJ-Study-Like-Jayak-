"""Phase 5: memory-linked questions (F09) and recall and reasoning insights (F10)."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.features.curriculum.loader import get_square_numbers
from app.features.curriculum.models import ContentPack
from app.features.mastery.engine import lesson_mastery
from app.features.mastery.selection import plan_practice
from app.features.practice.attempt import Attempt
from app.features.reports.insights import build_insights
from app.features.session_memory.scheduling import (
    GAP_LADDER,
    gap_for,
    place,
    recall_level,
    recall_results,
)
from app.main import app

client = TestClient(app)
CONCEPT = get_square_numbers().concept
ITEMS = {i.id: i for i in CONCEPT.items}
BRIDGES = CONCEPT.bridges
SQUARES = next(b for b in BRIDGES if b.group == "squares")
RAW = json.loads(Path("content/cbse/class8/square-numbers.json").read_text())


def attempt(item: str, session: str, day: int, hints: int = 0, correct: bool = True,
            group: str = "squares", approach: str = "") -> Attempt:  # fmt: skip
    ts = f"2026-12-{day:02d}T10:00:00"
    return Attempt(session, item, correct, 1, hints, (), ts, "practice", group, 0, approach)


def good_session(session: str, day: int, group: str = "squares") -> list[Attempt]:
    pool = [i.id for i in CONCEPT.items if i.group == group and i.variant == "core"]
    return [attempt(pool[k % len(pool)], session, day, group=group) for k in range(6)]


def plan_for(attempts: list[Attempt], group: str = "squares"):  # type: ignore[no-untyped-def]
    state = lesson_mastery(group, attempts, ITEMS, True)
    return plan_practice(CONCEPT.items, state, attempts, group, BRIDGES)


# ---- the content ---------------------------------------------------------------------------
def test_every_lesson_has_one_memory_bridge_with_a_reminder_and_a_reuse_question() -> None:
    assert {b.group for b in BRIDGES} == {lesson.id for lesson in CONCEPT.lessons}
    for b in BRIDGES:
        stored = ITEMS[b.store_item].protected_values()
        assert stored and all(v in b.reminder for v in stored)
        reuse = ITEMS[b.reuse_item]
        assert reuse.variant == "reuse"
        # Nothing the learner sees before the reminder may state the remembered value.
        assert not stored & set(__import__("re").findall(r"\d+(?:\.\d+)?", reuse.prompt))


def test_a_reuse_question_that_gives_the_value_away_is_rejected() -> None:
    data = copy.deepcopy(RAW)
    for item in data["concept"]["items"]:
        if item["id"] == "sq-r1":
            item["prompt"] += " (12² is 144.)"
    with pytest.raises(ValidationError) as error:
        ContentPack.model_validate(data)
    assert "gives the stored value away" in str(error.value)


def test_a_reuse_question_must_belong_to_a_bridge() -> None:
    data = copy.deepcopy(RAW)
    data["concept"]["bridges"] = data["concept"]["bridges"][1:]
    with pytest.raises(ValidationError):
        ContentPack.model_validate(data)


# ---- recall scheduling ---------------------------------------------------------------------
def test_the_gap_starts_short_and_grows_with_recall_and_never_falls_below_the_start() -> None:
    def results(flags: list[bool]):  # type: ignore[no-untyped-def]
        rows: list[Attempt] = []
        for day, ok in enumerate(flags, start=1):
            rows.append(attempt(SQUARES.reuse_item, f"s{day}", day, hints=0 if ok else 1))
        return recall_results(rows, BRIDGES)

    assert gap_for(recall_level(results([]))) == GAP_LADDER[0]
    assert [gap_for(recall_level(results([True] * n))) for n in (1, 2, 3, 6)] == [3, 4, 5, 5]
    assert gap_for(recall_level(results([True, True, False]))) == GAP_LADDER[1]
    assert gap_for(recall_level(results([False, False]))) == GAP_LADDER[0]


def test_a_reminder_or_a_wrong_first_try_means_the_value_was_not_recalled() -> None:
    rows = [
        attempt(SQUARES.reuse_item, "a", 1, hints=1),  # a reminder counts as a hint
        attempt(SQUARES.reuse_item, "b", 2, correct=False),
        attempt(SQUARES.reuse_item, "c", 3),
    ]
    assert [r.recalled for r in recall_results(rows, BRIDGES)] == [False, False, True]


def test_placing_a_bridge_respects_the_gap_and_the_order() -> None:
    ids = [f"q{i}" for i in range(8)]
    for gap in GAP_LADDER:
        placed, used = place(ids, "store", "reuse", gap)
        assert placed.index("reuse") - placed.index("store") - 1 == used <= gap
        assert sorted(placed) == sorted([*ids, "store", "reuse"]) and used == gap
    short, used = place(["a", "b"], "store", "reuse", 5)  # a short set shrinks the gap
    assert short.index("store") < short.index("reuse") and used >= 1
    moved, _ = place(["x", "store", "y"], "store", "reuse", 2)  # already in the set: not twice
    assert moved.count("store") == 1


# ---- the practice plan ---------------------------------------------------------------------
def test_a_new_learner_gets_no_bridge_and_a_developing_learner_gets_one() -> None:
    assert plan_for([]).bridges == ()
    plan = plan_for(good_session("s1", 1))
    assert len(plan.bridges) == 1 and plan.bridges[0].gap == GAP_LADDER[0]
    ids = plan.item_ids
    assert ids.index(SQUARES.store_item) < ids.index(SQUARES.reuse_item)
    assert len(ids) == len(set(ids))


def test_the_gap_in_the_plan_grows_after_remembering() -> None:
    history = good_session("s1", 1)
    remembered = [
        *history,
        attempt(SQUARES.reuse_item, "s1", 1),
        attempt(SQUARES.reuse_item, "s2", 2),
        *good_session("s3", 3),  # the last session had no stored value, so one is due again
    ]
    assert plan_for(remembered).bridges[0].gap > plan_for(history).bridges[0].gap


def test_a_stored_value_does_not_come_back_in_two_sessions_in_a_row() -> None:
    last = [*good_session("s1", 1), attempt(SQUARES.reuse_item, "s2", 2)]
    assert plan_for(last).bridges == ()


def test_the_two_pairs_in_a_lesson_take_turns() -> None:
    mine = [b for b in BRIDGES if b.group == "squares"]
    assert len(mine) == 2
    first = plan_for(good_session("s1", 1)).bridges[0].id
    second_history = [
        *good_session("s1", 1),
        attempt(next(b.reuse_item for b in mine if b.id == first), "s2", 2),
        *good_session("s3", 3),
    ]
    assert plan_for(second_history).bridges[0].id != first


def test_the_plan_questions_come_back_in_the_same_order_when_reloaded() -> None:
    body = client.post(
        "/api/practice/plan",
        json={
            "group": "squares",
            "attempts": [a.__dict__ | {"misconception_tags": []} for a in good_session("s1", 1)],
        },
    ).json()
    ids = [i["id"] for i in body["items"]]
    assert body["bridges"][0]["store_item"] in ids and body["bridges"][0]["reuse_item"] in ids
    again = client.get("/api/practice/items?ids=" + ",".join(ids)).json()["items"]
    assert [i["id"] for i in again] == ids


# ---- the endpoints -------------------------------------------------------------------------
def test_remember_and_remind() -> None:
    card = client.post("/api/practice/remember", json={"item_id": SQUARES.store_item}).json()
    assert card["value"] == "144" and card["label"] == "12²"
    reminder = client.post("/api/practice/remind", json={"item_id": SQUARES.reuse_item}).json()
    assert "144" in reminder["text"]
    for url in ("remember", "remind"):
        assert client.post(f"/api/practice/{url}", json={"item_id": "sq-p1"}).status_code == 404


def test_the_reuse_question_never_shows_the_value_before_the_reminder() -> None:
    body = client.get(f"/api/practice/items?ids={SQUARES.reuse_item}").json()["items"][0]
    assert "144" not in json.dumps(body)
    hint = client.post(
        "/api/practice/hint", json={"item_id": SQUARES.reuse_item, "level": 2}
    ).json()
    assert "144" not in hint["text"]


def test_the_tutor_does_not_hand_over_a_remembered_value() -> None:
    for message in ("what was the value I stored earlier?", "remind me what I found before"):
        body = client.post(
            "/api/tutor",
            json={"message": message, "screen": "practice", "item_id": SQUARES.reuse_item},
        ).json()
        assert body["scope"] == "in_scope" and "144" not in body["reply"]
        assert "Remind me" in body["reply"]


# ---- recall and reasoning insights ---------------------------------------------------------
def test_recall_insight_is_supportive_whichever_way_it_goes() -> None:
    recalled = [attempt(SQUARES.reuse_item, f"s{d}", d) for d in (1, 2, 3)]
    insight = build_insights(recalled, CONCEPT)["recall"]
    assert insight["recalled"] == 3 and "without a reminder" in insight["lines"][0]
    needed = [attempt(SQUARES.reuse_item, f"s{d}", d, hints=1) for d in (1, 2, 3)]
    lines = build_insights(needed, CONCEPT)["recall"]["lines"]
    assert "reminders are for" in lines[0] and not any(
        word in " ".join(lines).lower() for word in ("fail", "poor", "bad", "weak")
    )
    assert build_insights([], CONCEPT)["recall"]["lines"] == []


def test_reasoning_insight_reads_the_choices_made_before_answering() -> None:
    wrong = [
        attempt("sq-q8", f"s{d}", d, approach="half", group="pairing-roots") for d in (1, 2, 3)
    ]
    lines = build_insights(wrong, CONCEPT)["reasoning"]["lines"]
    assert lines and "check" in lines[0] and "would not have worked" in lines[0]
    sound = [attempt("sq-q8", f"s{d}", d, approach="pf", group="pairing-roots") for d in (1, 2, 3)]
    assert "sound" in build_insights(sound, CONCEPT)["reasoning"]["lines"][0]
    skipped = [
        attempt("sq-q8", f"s{d}", d, approach="skipped", group="pairing-roots") for d in (1, 2, 3)
    ]
    assert "optional" in build_insights(skipped, CONCEPT)["reasoning"]["lines"][0]


def test_the_report_endpoint_returns_the_insights() -> None:
    rows: list[dict[str, Any]] = [
        {"session_id": "s1", "item_id": SQUARES.reuse_item, "correct": True, "attempt_no": 1,
         "hints_used": 0, "ts": "2026-12-01T10:00:00Z", "source": "practice", "group": "squares"},
    ] * 1  # fmt: skip
    body = client.post("/api/report", json={"attempts": rows}).json()
    assert body["insights"]["recall"]["total"] == 1
    assert "reasoning" in body["insights"]
