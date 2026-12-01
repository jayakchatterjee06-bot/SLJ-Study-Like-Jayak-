"""Hidden extra questions, rotation so sets do not repeat, and the shared thought prompt."""

from collections import Counter

from fastapi.testclient import TestClient

from app.features.curriculum.loader import get_square_numbers
from app.features.mastery.engine import lesson_mastery
from app.features.mastery.selection import plan_practice
from app.features.practice import service as practice
from app.features.practice.attempt import Attempt
from app.main import app

client = TestClient(app)
CONCEPT = get_square_numbers().concept
ITEMS = {i.id: i for i in CONCEPT.items}
LESSONS = [lesson.id for lesson in CONCEPT.lessons]


def simulate(group: str, sessions: int) -> list[list[str]]:
    attempts: list[Attempt] = []
    sets: list[list[str]] = []
    for n in range(1, sessions + 1):
        state = lesson_mastery(group, attempts, ITEMS, True)
        plan = plan_practice(CONCEPT.items, state, attempts, group, CONCEPT.bridges)
        sets.append(plan.item_ids)
        for k, item_id in enumerate(plan.item_ids):
            source = "flawed" if ITEMS[item_id].variant == "flawed" else "practice"
            attempts.append(
                Attempt(f"s{n}", item_id, True, 1, 0, (), f"2026-12-{n:02d}T10:{k:02d}:00",
                        source, group)
            )  # fmt: skip
    return sets


def test_every_lesson_has_ten_hidden_extra_questions() -> None:
    counts = Counter(i.group for i in CONCEPT.items if i.variant == "extra")
    assert {lesson: counts[lesson] for lesson in LESSONS} == dict.fromkeys(LESSONS, 10)


def test_extra_questions_are_hidden_from_the_fixed_sets_and_counts() -> None:
    sets = {s["id"]: s["count"] for s in client.get("/api/practice/sets").json()["sets"]}
    regular = Counter(i.group for i in CONCEPT.items if practice.is_regular(i))
    assert sets == {lesson: regular[lesson] for lesson in LESSONS}
    for lesson in LESSONS:
        fixed = client.get(f"/api/practice/items?group={lesson}").json()["items"]
        assert not [
            i for i in fixed if ITEMS[i["id"]].variant in ("extra", "trap", "reuse", "flawed")
        ]


def test_no_two_questions_share_the_same_wording() -> None:
    prompts = Counter(i.prompt for i in CONCEPT.items if i.role == "practice")
    assert [p for p, n in prompts.items() if n > 1] == []


def test_a_first_set_is_ordinary_and_later_sets_bring_in_the_spare_questions() -> None:
    for lesson in LESSONS:
        sets = simulate(lesson, 3)
        variants = [[ITEMS[i].variant for i in s] for s in sets]
        # A lesson with few gentle questions borrows spares even in the first set.
        assert variants[0].count("extra") <= 4, lesson
        assert variants[1].count("extra") + variants[2].count("extra") >= 3, lesson


def test_consecutive_sets_share_few_questions_and_a_lesson_offers_a_wide_choice() -> None:
    for lesson in LESSONS:
        sets = simulate(lesson, 6)
        overlaps = [len(set(sets[k]) & set(sets[k + 1])) for k in range(5)]
        assert max(overlaps) <= 3, (lesson, overlaps)
        assert len({i for s in sets for i in s}) >= 20, lesson


def test_a_stored_pair_a_trap_and_a_flawed_question_do_not_repeat_every_set() -> None:
    for lesson in LESSONS:
        sets = simulate(lesson, 6)
        flawed = [i for s in sets for i in s if ITEMS[i].variant == "flawed"]
        assert len(flawed) == len(set(flawed)) <= 1, lesson  # shown once only
        traps = [[i for i in s if ITEMS[i].variant == "trap"] for s in sets]
        assert all(not (a and b and a == b) for a, b in zip(traps, traps[1:], strict=False))
        reuse = [[i for i in s if ITEMS[i].variant == "reuse"] for s in sets]
        assert all(not (a and b) for a, b in zip(reuse, reuse[1:], strict=False)), lesson


# ---- the thought prompt looks the same everywhere ------------------------------------------
PROMPT = "Before you solve this, how are you thinking about it?"


def test_every_thought_prompt_has_the_same_wording_and_the_same_shared_options() -> None:
    for item in CONCEPT.items:
        if item.thinking:
            assert item.thinking.prompt == PROMPT, item.id
            body = practice.public_item(item)["thinking"]
            texts = [a["text"] for a in body["approaches"]]
            assert "Something about the question looks odd to me" in texts, item.id
            assert "I'm not sure where to start" in texts, item.id
    flawed = practice.public_item(ITEMS["sq-f1"])["thinking"]
    plain = practice.public_item(ITEMS["sq-p3"], think=True)["thinking"]
    assert flawed == plain  # a flawed question's prompt is identical to any other generic one
    assert practice.public_item(ITEMS["sq-p3"])["thinking"] is None


def test_the_shared_options_answer_the_same_way_on_every_question() -> None:
    def reply(item_id: str, option: str) -> dict[str, object]:
        body: dict[str, object] = client.post(
            "/api/practice/approach", json={"item_id": item_id, "approach_id": option}
        ).json()
        return body

    for option in ("g-method", "g-picture", "g-estimate", "g-unsure"):
        assert reply("sq-f1", option) == reply("sq-p3", option)
    assert reply("sq-p3", "g-odd")["verdict"] == "unclear"
    assert reply("sq-f1", "g-odd")["spotted"] is True


def test_about_a_third_of_the_other_questions_ask_how_you_are_thinking() -> None:
    attempts: list[Attempt] = []
    state = lesson_mastery("squares", attempts, ITEMS, True)
    asked = total = 0
    for n in range(8):
        pool = [
            Attempt(
                f"s{n}",
                "sq-p1",
                True,
                1,
                0,
                (),
                f"2026-12-{n + 1:02d}T10:00:00",
                "practice",
                "squares",
            )
        ]
        attempts += pool
        plan = plan_practice(CONCEPT.items, lesson_mastery("squares", attempts, ITEMS, True),
                             attempts, "squares", CONCEPT.bridges)  # fmt: skip
        eligible = [i for i in plan.item_ids[1:] if not ITEMS[i].thinking and not ITEMS[i].flaw
                    and ITEMS[i].difficulty >= 2]  # fmt: skip
        asked += len([i for i in plan.think if i in eligible])
        total += len(eligible)
    del state
    assert 0.15 <= asked / total <= 0.55, (asked, total)


def test_the_plan_reports_which_questions_ask_and_resuming_keeps_them() -> None:
    attempts = [
        {"session_id": "old", "item_id": "sq-p1", "correct": True, "attempt_no": 1,
         "ts": f"2026-11-30T10:0{k}:00Z", "source": "practice", "group": "squares"}
        for k in range(6)
    ]  # fmt: skip
    body = client.post("/api/practice/plan", json={"group": "squares", "attempts": attempts}).json()
    ids = [i["id"] for i in body["items"]]
    asked = {i["id"] for i in body["items"] if i["thinking"]}
    assert set(body["think"]) <= asked
    again = client.get(
        "/api/practice/items", params={"ids": ",".join(ids), "think": ",".join(body["think"])}
    ).json()["items"]
    assert {i["id"] for i in again if i["thinking"]} == asked
