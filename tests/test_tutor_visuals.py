"""The picture that appears beside a tutor explanation."""

import re
from dataclasses import replace
from decimal import Decimal
from typing import Any, Literal

import pytest
from fastapi.testclient import TestClient

from app.features.curriculum.loader import get_pack, get_square_numbers
from app.features.tutor import visuals
from app.features.tutor.mock import MockAdapter
from app.features.tutor.port import AdapterReply, Intent, TutorContext
from app.features.tutor.service import answer_question
from app.main import app

client = TestClient(app)
G8 = get_square_numbers().concept
_G7 = get_pack("squares-cubes-exponents", "7")
assert _G7 is not None
G7 = _G7
ALL = frozenset(visuals.KINDS)


def ctx(
    item_id: str = "sq-p3", allowed: bool = False, kinds: frozenset[str] = ALL, **more: Any
) -> TutorContext:
    base = TutorContext(
        topic=G8.title, objective=G8.objectives[0], mental_model=G8.mental_model, screen="practice",
        stage=None, item=G8.item(item_id), hints_used=0, answer_allowed=allowed, current_n=None,
        visual_kinds=kinds,
    )  # fmt: skip
    return replace(base, **more)


def ask(message: str, **more: Any) -> dict[str, Any] | None:
    found: dict[str, Any] | None = answer_question(
        message, ctx(**more), MockAdapter(), G8.notes
    ).visual
    return found


def words(picture: dict[str, Any] | None) -> str:
    assert picture is not None
    return " ".join([str(picture["title"]), *picture["steps"]])


# ---- every picture is built from its numbers ---------------------------------------------------
@pytest.mark.parametrize("kind", visuals.KINDS)
def test_every_kind_builds_from_each_of_its_example_numbers(kind: str) -> None:
    for params in visuals.ALTERNATIVES[kind]:
        picture = visuals.build(kind, params)
        assert picture and picture.steps and picture.title, (kind, params)


def test_numbers_outside_the_allowed_range_make_no_picture() -> None:
    assert visuals.build("square_growth", {"n": 99}) is None
    assert visuals.build("powers_divide", {"base": 2, "m": 3, "k": 5}) is None  # cannot cancel more
    assert visuals.build("cube_layers", {"n": 2, "x": 1}) is None  # wrong parameters
    assert visuals.build("nonsense", {"n": 3}) is None


def test_the_sentences_agree_with_the_numbers() -> None:
    growth = visuals.build("square_growth", {"n": 7})
    assert growth and "7 + 7 + 1 = 15 new tiles" in growth.steps[-1] and "64" in growth.steps[-1]
    cube = visuals.build("cube_layers", {"n": 4})
    assert cube and "4 × 4 = 16" in cube.steps[1] and "64" in cube.steps[2]
    power = visuals.build("powers_multiply", {"base": 2, "m": 3, "k": 2})
    assert power and "3 + 2 = 5" in power.steps[-1] and "2⁵" in power.steps[-1]
    zero = visuals.build("powers_divide", {"base": 6, "m": 3, "k": 3})
    assert zero and "6⁰" in zero.steps[-1]


# ---- choosing the picture --------------------------------------------------------------------
QUESTIONS = [
    ("why is 12² not 24", "square_vs_double", {"n": 12}),
    ("why is 7² different from 7 x 2", "square_vs_double", {"n": 7}),
    ("how many new tiles when a 9 by 9 square grows to 10 by 10", "square_growth", {"n": 9}),
    ("why is there a corner tile when a square grows", "square_growth", None),
    ("what is the square root of 49", "root_tiles", {"n": 7}),
    ("what does √81 mean", "root_tiles", {"n": 9}),
    ("where is the square root of 50", "number_line", {"n": 50}),
    ("why do odd numbers add up to squares", "odd_layers", None),
    ("if we add 2 squares, will we get a square?", "add_squares", None),
    ("what is 3² + 4²", "add_squares", {"a": 3, "b": 4}),
    (
        "what if we add 2 identical squares side by side, do we get a bigger square ?",
        "add_squares",
        {"a": 3, "b": 3},
    ),
    (
        "if I put two squares of the same size next to each other what shape is it",
        "add_squares",
        None,
    ),
    ("what if I put two 4 by 4 squares side by side", "add_squares", {"a": 4, "b": 4}),
    ("what happens if I subtract two squares", "subtract_squares", None),
    ("why is 5² − 3² a rectangle", "subtract_squares", {"a": 5, "b": 3}),
    ("how many odd numbers do I take away from 144 to reach 0", "peel_layers", {"n": 12}),
    ("I take away 1, then 3, then 5 from 100. why does it end at zero", "peel_layers", {"n": 10}),
    ("what is a cube", "cube_layers", None),
    ("how do I find 4³", "cube_layers", {"n": 4}),
    ("how do I find the prime factors of 60", "factor_tree", {"n": 60}),
    ("why is 2³ × 2² = 2⁵", "powers_multiply", {"base": 2, "m": 3, "k": 2}),
    ("explain 2^5 ÷ 2^2", "powers_divide", {"base": 2, "m": 5, "k": 2}),
    ("what is a power of a power", "powers_nested", None),
    ("what is 5⁻²", "power_ladder", {"base": 5}),
    ("why is anything to the power 0 equal to 1", "powers_divide", None),
]


@pytest.mark.parametrize(("message", "kind", "params"), QUESTIONS)
def test_the_picture_matches_the_question(
    message: str, kind: str, params: dict[str, int] | None
) -> None:
    numbers = tuple(Decimal(n) for n in __import__("re").findall(r"\d+", message))
    picture = visuals.rule_based(message, "", numbers, ALL, None)
    assert picture and picture.kind == kind, message
    if params:
        assert {k: picture.params[k] for k in params} == params


@pytest.mark.parametrize("message", ["tell me a joke", "hello", "what is the capital of France"])
def test_an_off_topic_message_gets_no_picture(message: str) -> None:
    assert ask(message) is None


@pytest.mark.parametrize(
    "message",
    ["can I have a hint", "I am confused", "just tell me the answer", "why?", "I don't get it"],
)
def test_every_doubt_about_the_topic_gets_a_picture(message: str) -> None:
    picture = ask(message)
    assert picture and picture["steps"]


@pytest.mark.parametrize("message", ["can I have a hint", "just tell me the answer"])
def test_a_request_for_the_answer_gets_a_picture_that_does_not_show_it(message: str) -> None:
    picture = ask(message, item_id="sq-p3")  # sq-p3 asks "What is 12²?" (144)
    assert "144" not in words(picture)


@pytest.mark.parametrize(
    ("message", "kind"),
    [
        ("what is a square number", "square_numbers"),
        ("is 144 a perfect square", "prime_pairs"),
        ("what is an exponent", "power_meaning"),
    ],
)
def test_the_new_pictures_are_chosen(message: str, kind: str) -> None:
    numbers = tuple(Decimal(n) for n in __import__("re").findall(r"\d+", message))
    picture = visuals.rule_based(message, "", numbers, ALL, None)
    assert picture and picture.kind == kind


def test_the_picture_follows_the_lesson_when_the_doubt_names_nothing() -> None:
    cubes = visuals.rule_based("I don't get it", "", (), ALL, None, "Cubes and cube roots")
    assert cubes and cubes.kind == "cube_layers"
    powers = visuals.rule_based("I don't get it", "", (), ALL, None, "Laws of exponents")
    assert powers and powers.kind == "power_meaning"


def test_the_layers_and_splits_get_one_step_each() -> None:
    layers = visuals.build("odd_layers", {"n": 5})
    assert layers and len(layers.steps) == 6 and "1 + 3 + 5 + 7 + 9 = 25" in layers.steps[-1]
    tree = visuals.build("factor_tree", {"n": 60})
    assert tree and len(tree.steps) == 4 and "60 = 2 × 2 × 3 × 5" in tree.steps[-1]
    prime = visuals.build("factor_tree", {"n": 13})
    assert prime and len(prime.steps) == 1


# ---- never the answer to a question that is still open -----------------------------------------
def test_an_open_question_never_gets_a_picture_that_shows_its_answer() -> None:
    open_one = ask("why is 12² not 24", item_id="sq-p3")  # sq-p3 asks "What is 12²?" (144)
    assert open_one and open_one["swapped"] is True
    text = words(open_one)
    assert "144" not in text and "12" not in text.replace("12²", "")
    solved = ask("why is 12² not 24", item_id="sq-p3", allowed=True)
    assert solved and solved["swapped"] is False and solved["params"] == {"n": 12}
    assert "144" in words(solved)


def test_a_remembered_value_is_not_shown_either() -> None:
    reuse = ctx("sq-r1", hidden_values=("144",))
    out = answer_question("why is 12² not 24", reuse, MockAdapter(), G8.notes)
    assert out.visual and "144" not in words(dict(out.visual))


# ---- the pictures a chapter level can show --------------------------------------------------
def test_grade_7_has_no_factor_tree_or_negative_power_picture() -> None:
    from app.api import _visual_kinds

    seven, eight = _visual_kinds(G7.concept), _visual_kinds(G8)
    assert {"factor_tree", "power_ladder"} <= eight and not {"factor_tree", "power_ladder"} & seven
    assert {"powers_multiply", "cube_layers", "square_growth"} <= seven
    assert ask("how do I find the prime factors of 60", kinds=seven) is None


# ---- a model's own suggestion is checked ----------------------------------------------------
class Suggesting:
    mode: Literal["demo", "ai"] = "ai"

    def __init__(
        self, visual: dict[str, object] | None, text: str = "A cube has three layers of tiles."
    ) -> None:
        self.visual, self.text = visual, text

    def reply(self, message: str, intent: Intent, c: TutorContext) -> AdapterReply:
        return AdapterReply(self.text, True, self.visual)

    def in_scope(self, message: str, c: TutorContext) -> bool:
        return True

    def evaluate_approach(self, text: str, c: TutorContext) -> None:
        return None


def test_a_valid_model_suggestion_is_used() -> None:
    out = answer_question(
        "explain the cube to me",
        ctx("cb-n1"),
        Suggesting({"kind": "cube_layers", "n": 5}),
        G8.notes,
    )
    assert out.visual and out.visual["kind"] == "cube_layers" and out.visual["params"] == {"n": 5}


@pytest.mark.parametrize(
    "bad",
    [
        {"kind": "rocket", "n": 3},
        {"kind": "cube_layers", "n": 99},
        {"kind": "cube_layers"},
        {"kind": "cube_layers", "n": "5"},
        {"kind": "cube_layers", "n": True},
    ],
)
def test_an_invalid_model_suggestion_falls_back_to_the_rules(bad: dict[str, object]) -> None:
    out = answer_question("explain the cube to me", ctx("cb-n1"), Suggesting(bad), G8.notes)
    picture: dict[str, Any] = dict(out.visual or {})
    assert picture["kind"] == "cube_layers" and 2 <= picture["params"]["n"] <= 6


def test_a_refusal_or_a_failed_check_carries_no_picture() -> None:
    assert (
        answer_question("tell me a joke about cubes", ctx("cb-n1"), MockAdapter(), G8.notes).visual
        is None
    )


# ---- through the API ------------------------------------------------------------------------
def test_the_tutor_endpoint_returns_the_picture() -> None:
    body = client.post(
        "/api/tutor",
        json={"message": "why is 7² not 14", "screen": "lesson", "lesson_id": "squares"},
    ).json()
    assert body["scope"] == "in_scope" and body["visual"]["kind"] == "square_vs_double"
    assert body["visual"]["params"] == {"n": 7} and len(body["visual"]["steps"]) == 3
    off = client.post(
        "/api/tutor", json={"message": "who won the cricket world cup", "screen": "lesson"}
    ).json()
    assert off["scope"] == "refused" and off["visual"] is None


def test_the_level_picked_decides_the_pictures() -> None:
    cookie = {"Cookie": "slj_choice=squares-cubes-exponents:7"}
    asked = {"message": "how do I find the prime factors of 60", "screen": "lesson"}
    assert client.post("/api/tutor", json=asked).json()["visual"]["kind"] == "factor_tree"
    assert client.post("/api/tutor", json=asked, headers=cookie).json()["visual"] is None


def test_taking_odd_layers_away_removes_one_layer_per_step() -> None:
    peel = visuals.build("peel_layers", {"n": 12})
    assert peel and len(peel.steps) == 14
    assert "144 − 1 = 143" in peel.steps[1] and "144 − 144 = 0" in peel.steps[12]
    assert "12 odd numbers" in peel.steps[-1] or "12 layers" in peel.steps[-1]


def test_adding_two_squares_shows_both_shapes_and_the_leftover_tiles() -> None:
    different = visuals.build("add_squares", {"a": 2, "b": 3})
    assert different and "uneven shape" in different.steps[1] and "13" in different.steps[1]
    assert "4 tiles are left over" in different.steps[2] and "3² + 4²" in different.steps[3]
    same = visuals.build("add_squares", {"a": 3, "b": 3})
    assert same and "rectangle, 3 rows with 6 tiles" in same.steps[1]
    works = visuals.build("add_squares", {"a": 3, "b": 4})
    assert works and "25 = 5²" in works.steps[2] and "2² + 3² = 4 + 9 = 13" in works.steps[3]
    assert visuals.build("add_squares", {"a": 4, "b": 3}) is None


def test_taking_one_square_from_another_makes_a_rectangle() -> None:
    sub = visuals.build("subtract_squares", {"a": 5, "b": 3})
    assert sub and "2 by 8 rectangle: 2 × 8 = 16" in sub.steps[2] and "16 = 4²" in sub.steps[3]
    no = visuals.build("subtract_squares", {"a": 4, "b": 3})
    assert no and "Not here" in no.steps[3]


def test_the_tutor_answers_adding_two_squares_from_the_checked_note() -> None:
    from app.features.tutor.notes import select_notes

    for pack in (G8, G7.concept):
        found = select_notes("if we add 2 squares, will we get a square?", pack.notes)
        assert found and found[0].id == "adding-squares"
    body = client.post(
        "/api/tutor",
        json={"message": "if we add 2 squares, will we get a square?", "screen": "lesson"},
    ).json()
    assert "13" in body["reply"] and body["visual"]["kind"] == "add_squares"


def test_a_question_about_adding_squares_overrides_a_different_model_suggestion() -> None:
    from app.features.tutor.port import AdapterReply
    from app.features.tutor.service import pick_visual

    draft = AdapterReply(text="x", visual={"kind": "square_vs_double", "n": 3})
    picked = pick_visual(
        "what if we add 2 identical squares side by side, do we get a bigger square?",
        "Two identical squares make a rectangle.", (Decimal(2),), ctx(), draft,
    )  # fmt: skip
    assert picked and picked["kind"] == "add_squares" and picked["params"] == {"a": 3, "b": 3}


# ---- the picture follows the numbers the learner asked about ------------------------------
@pytest.mark.parametrize(
    ("message", "kind", "number"),
    [
        ("What is 7²?", "square_vs_double", "7"),
        ("What is 12²?", "square_vs_double", "12"),
        ("what is the cube of 4", "cube_layers", "4"),
        ("what is the square root of 49?", "root_tiles", "7"),
        ("what is 2^5", "power_meaning", "2"),
    ],
)
def test_the_picture_uses_the_numbers_in_the_question(message: str, kind: str, number: str) -> None:
    picture = ask(message, item_id="cb-n1", allowed=True)
    assert picture is not None and picture["kind"] == kind, picture
    assert number in set(re.findall(r"\d+", words(picture)))


@pytest.mark.parametrize(
    ("message", "suggestion"),
    [
        ("What is 7²?", {"kind": "add_squares", "a": 2, "b": 3}),
        ("What is 12²?", {"kind": "square_vs_double", "n": 5}),
        ("what is the cube of 4", {"kind": "cube_layers", "n": 3}),
        ("what is the square root of 49?", {"kind": "root_tiles", "n": 5}),
        ("what is 2^5", {"kind": "power_meaning", "base": 3, "m": 4}),
    ],
)
def test_a_model_picture_for_other_numbers_is_never_shown(
    message: str, suggestion: dict[str, object]
) -> None:
    out = answer_question(message, ctx("cb-n1", allowed=True), Suggesting(suggestion), G8.notes)
    assert out.visual is not None
    shown = set(re.findall(r"\d+", words(out.visual)))
    assert shown & visuals.numbers_asked(message), (message, out.visual)
    assert out.visual["params"] != {k: v for k, v in suggestion.items() if k != "kind"}


def test_the_numbers_asked_ignore_exponents() -> None:
    assert visuals.numbers_asked("What is 7²?") == {"7"}
    assert visuals.numbers_asked("what is 2^5") == {"2"}
    assert visuals.numbers_asked("explain the cube to me") == set()


@pytest.mark.parametrize(
    ("message", "kind", "params"),
    [
        ("what happens when we add 2² and 3²", "add_squares", {"a": 2, "b": 3}),
        ("sum of 3² and 4²", "add_squares", {"a": 3, "b": 4}),
        ("subtract 3² from 5²", "subtract_squares", {"a": 5, "b": 3}),
    ],
)
def test_adding_or_taking_away_named_squares_draws_those_squares(
    message: str, kind: str, params: dict[str, int]
) -> None:
    picture = ask(message, item_id="cb-n1", allowed=True)
    assert picture is not None and picture["kind"] == kind and picture["params"] == params


def test_powers_of_different_bases_get_words_rather_than_a_wrong_picture() -> None:
    picture = ask("what is 2^3 x 3^2", item_id="ex-q1", allowed=True)
    assert picture is None or {"2", "3"} <= set(re.findall(r"\d+", words(picture)))
