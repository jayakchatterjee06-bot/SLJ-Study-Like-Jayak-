"""Phase 4: trap questions (F07) and flawed questions (F08)."""

import json
import re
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
        assert item.type == "numeric" and item.flaw, item.id
        assert item.flaw.catch and item.flaw.repair
        # The way in must look like any other numeric question.
        body = client.get(f"/api/practice/items?ids={item.id}").json()["items"][0]
        text = json.dumps(body)
        # The thought prompt is always there on a flawed question, worded like any other.
        assert body["thinking"]["prompt"] == "Before you solve this, how are you thinking about it?"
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
        "/api/practice/approach", json={"item_id": "sq-f1", "approach_id": "g-odd"}
    )
    assert notice.json()["spotted"] is True and notice.json()["reveal"]["catch"]
    plan = client.post(
        "/api/practice/approach", json={"item_id": "sq-f1", "approach_id": "g-method"}
    )
    assert "spotted" not in plan.json() and "reveal" not in plan.json()
    assert "negative" not in json.dumps(plan.json()).lower()
    # On a valid question the same option is harmless, and the wording gives nothing away.
    fine = client.post("/api/practice/approach", json={"item_id": "sq-p3", "approach_id": "g-odd"})
    assert "spotted" not in fine.json() and "nothing is wrong" in fine.json()["response"].lower()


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


def test_a_flawed_question_is_shown_once_and_never_repeated() -> None:
    base = good_session("squares", "s1", 1) + [attempt("sq-f1", "s1", 1, "squares", "flawed")]
    later = [*base]
    for n in range(2, 8):
        later += good_session("squares", f"s{n}", n)
    for attempts in (base, later):
        assert not [i for i in plan_for("squares", attempts).item_ids if i == "sq-f1"]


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


# ---- spotting the catch must not be credited for restating or planning the sum -------------
NAIVE_PLANS = {
    "sq-f1": [
        "multiply minus 7 by minus 7",
        "multiply -7 by -7",
        "side times side with negative 7",
        "(-7) x (-7)",
        "I will square the negative number",
        "negative seven times negative seven",
        "find the area using side squared",
        "7 squared is 49 so area is 49",
        "I can't remember the formula",
        "use side times side, not add",
        "square the side",
    ],
    "sr-f1": [
        "find the number that times itself is negative 16",
        "take the square root of -16",
        "area is side times side so I divide",
        "use the negative area",
        "root of minus 16",
        "I don't know how to start",
        "find the side, not the perimeter",
        "the square has a negative area of 16",
        "a square with negative area, so the side is -4",
    ],
    "pf-f1": [
        "list the factors of 21 and add them",
        "1 + 21 = 22",
        "factors are 1, 3, 7 and 21",
        "add 1 and 21 since it is prime",
        "I can't remember what prime means",
        "write down all the factors of the number",
    ],
    "rp-f1": [
        "break 90 into primes and pair them",
        "2 x 3 x 3 x 5 then pair the 3s",
        "take one from each pair",
        "find the exact whole number root",
        "I will pair the prime factors, not the digits",
        "factorise first",
        "the 3s pair",
        "pair the 2 and 5 with the 3s",
        "the 2 and 5 pair up",
    ],
    "er-f1": [
        "estimate both roots and find n",
        "root 10 is about 3 and root 11 is about 3",
        "look for a whole number between them",
        "I can't do roots in my head",
        "compare the squares of 3 and 4",
    ],
    "ld-f1": [
        "find the exact value using long division",
        "pair the digits and divide both ways",
        "I want the exact answer",
        "keep dividing till I get it",
        "I can't do long division fast",
        "write 2 as 2.00 00 and start",
    ],
    "ss-f1": [
        "use both the perimeter and the area",
        "perimeter divided by 4",
        "find the side from the area and the perimeter both",
        "use the exact numbers given",
        "I don't know which fact to use",
        "side is perimeter over four",
        "7.5 squared is 50",
        "7.5 squared is about 50",
        "side is 7.5, check 7.5 squared",
    ],
    "cb-f1": [
        "factorise 100 and group in threes",
        "find the cube root of 100 exactly",
        "guess 5 and check",
        "prime factors of 100",
        "I can't see how to start",
        "take one factor from each group",
    ],
    "ex-f1": [
        "turn it into a fraction",
        "zero squared first",
        "0 to the power minus 2",
        "write it as 1 over 0 squared and work it out",
        "I don't know what negative power means",
        "flip it and square",
    ],
    "pp-f1": [
        "put m = 1 in each",
        "2m is 2, m squared minus 1 is 0, m squared plus 1 is 2",
        "find the largest of the three numbers",
        "substitute and compare",
        "I can't remember the rule",
        "m squared plus 1 is the biggest",
    ],
}
NOTICING_THOUGHTS = {
    "sq-f1": [
        "a side can't be negative",
        "lengths are never negative",
        "you can't have a negative side",
        "negative length is not possible",
        "a side can't be minus",
        "minus side makes no sense",
        "how can the side be minus 7",
        "length can't be less than zero? it is negative here, impossible",
        "the side being -7 is wrong",
    ],
    "sr-f1": [
        "area can't be negative",
        "you can't have a negative area",
        "squares are never negative",
        "minus 16 area is impossible",
        "an area of -16 doesn't make sense",
        "area is never minus",
        "no square has negative area",
        "no square can have a negative area",
        "there's no such thing as a negative area",
        "a square can't have negative area",
    ],
    "pf-f1": [
        "21 is not prime",
        "21 isn't a prime, it's 3 times 7",
        "21 is divisible by 3",
        "21 isn't prime",
        "21 is wrong, it is not a prime number",
    ],
    "rp-f1": [
        "90 is not a perfect square",
        "the 2 and 5 have no partner",
        "there is no whole number root",
        "90 isn't a perfect square",
        "2 and 5 are left over, no pair",
        "it won't pair up fully",
        "the 2 and 5 don't pair",
        "2 and 5 do not pair",
        "the 2 and the 5 are not paired",
        "2 and 5 can't make pairs",
    ],
    "er-f1": [
        "there is no whole number between them",
        "nothing lies between",
        "they are too close",
        "no integer fits between those roots",
        "there is no such whole number",
    ],
    "ld-f1": [
        "it never ends",
        "root 2 goes on forever",
        "it is irrational so no exact value",
        "the digits don't end so no exact answer",
        "root 2 is infinite, can't be exact",
        "it doesn't stop",
    ],
    "ss-f1": [
        "the two facts contradict each other",
        "perimeter and area don't agree",
        "they give different answers",
        "the numbers don't agree",
        "the perimeter and the area don't match",
        "both facts can't be true",
        "too much information and it conflicts",
        "7.5 squared is not 50",
        "7.5² isn't 50",
        "7.5 x 7.5 is 56.25, not 50",
        "7.5 times 7.5 doesn't give 50",
        "a side of 7.5 does not make an area of 50",
    ],
    "cb-f1": [
        "100 is not a perfect cube",
        "there is no whole number cube root",
        "it's between 4 and 5",
        "100 isn't a cube",
        "no whole cube root exists, can't be done",
        "100 has no groups of three",
    ],
    "ex-f1": [
        "you can't divide by zero",
        "it is undefined",
        "that would be dividing by 0",
        "zero in the bottom isn't possible",
        "the answer is undefined, zero to a negative power is wrong",
    ],
    "pp-f1": [
        "m must be greater than 1",
        "that gives a side of 0",
        "it is not a real triplet",
        "one side would be 0",
        "a side of zero is impossible",
        "a triangle can't have a side that is 0",
    ],
    "*": [
        "something is wrong with this question",
        "this question is flawed",
        "it's a trick question",
        "something's off about this question",
        "the question looks wrong to me",
    ],
}


def test_restating_or_planning_the_question_is_not_spotting_the_catch() -> None:
    from app.features.practice.service import notices_flaw

    credited = [
        (item_id, text)
        for item_id, plans in NAIVE_PLANS.items()
        for text in plans
        if notices_flaw(ITEMS[item_id], text)
    ]
    assert credited == []


def test_a_thought_that_really_names_the_catch_is_credited() -> None:
    from app.features.practice.service import notices_flaw

    missed = [
        (item_id, text)
        for item_id, texts in NOTICING_THOUGHTS.items()
        for text in texts
        for target in ([item_id] if item_id != "*" else ["sq-f1", "ex-f1"])
        if not notices_flaw(ITEMS[target], text)
    ]
    assert missed == []


def test_every_flawed_question_has_naive_plans_and_noticing_thoughts_in_this_test() -> None:
    assert {i.id for i in FLAWED} == set(NAIVE_PLANS) == set(NOTICING_THOUGHTS) - {"*"}


# ---- trap feedback names the step without spelling out the answer ---------------------------
def test_trap_feedback_does_not_spell_out_the_answer() -> None:
    for item in TRAPS:
        protected = item.protected_values()
        for rule in item.misconceptions:
            assert not protected & set(re.findall(r"\d+(?:\.\d+)?", rule.feedback)), item.id
    first = ITEMS["sq-tr1"].misconceptions[0].feedback
    assert "− 1" not in first and "- 1" not in first
    assert "6 × 6 × 6" not in ITEMS["cb-tr1"].misconceptions[0].feedback


# ---- the demo tutor -------------------------------------------------------------------------
def ask_tutor(message: str, item_id: str, **extra: Any) -> str:
    body = {"message": message, "screen": "practice", "item_id": item_id, **extra}
    reply: str = client.post("/api/tutor", json=body).json()["reply"]
    return reply


def test_the_demo_tutor_never_confirms_a_number_before_the_answer_box_does() -> None:
    for item_id, number in (("sq-f1", "49"), ("sq-p3", "144"), ("cb-q1", "3")):
        reply = ask_tutor(f"is it {number}?", item_id)
        assert "matches" not in reply and "right" not in reply.lower().split("press")[0]
        assert "answer box" in reply and number not in reply


def test_the_demo_tutor_keeps_the_square_grid_to_the_squares_lesson() -> None:
    for item_id in ("cb-q1", "ex-q1", "pp-q1"):
        for message in ("I'm not sure", "why does this work?", "I'm stuck", "give me a hint"):
            reply = ask_tutor(message, item_id).lower()
            assert "grid" not in reply and "tiles" not in reply, (item_id, message, reply)


def test_the_demo_tutor_does_not_ask_why_twice() -> None:
    for state in ("exploring", "developing", "proficient", "retained"):
        reply = ask_tutor(
            "I think it is 24", "sq-p3", learner={"state": state, "repeated": [], "hint_rate": 0}
        )
        assert reply.lower().count("why") <= 1 and reply.count("?") <= 2, reply
