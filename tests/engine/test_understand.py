"""The offline reader of a child's request: intents and slots (expected values taken from v68.3)."""

from typing import Any

import pytest

from app.features.engine.understand import (
    COLOURS,
    Intent,
    colour_in,
    fix_typos,
    objects_in,
    read,
    slots_of,
)

RED = {"name": "red", "hex": "#dc2626"}
BLUE = {"name": "blue", "hex": "#2563eb"}
BALLOONS = {"emoji": "🎈", "plural": "balloons", "one": "balloon"}

CASES: list[tuple[str, str | None, dict[str, Any]]] = [
    ("make it about cricket", "change", {"place": "cricket"}),
    (
        "8 by 8 with red balloons please",
        "change",
        {"size": (8, 8), "item": BALLOONS, "colour": RED},
    ),
    ("i want 7 by 7 with red ballons", "change", {"size": (7, 7), "item": BALLOONS, "colour": RED}),
    ("make a 6x6 square of blue stars", "change", {"size": (6, 6), "colour": BLUE}),
    ("same problem with red balloons", "change", {"item": BALLOONS, "colour": RED}),
    ("red balloons", "change", {"item": BALLOONS, "colour": RED}),
    ("erd tiles", "change", {"colour": RED}),
    ("give me a square puzzle of 8x8 red", "change", {"size": (8, 8), "new_one": True}),
    ("use 15 instead", "change", {"nums": [15]}),
    ("change the point to (4, -2)", "change", {"point": (4, -2), "nums": [4, -2]}),
    ("bigger numbers", "change", {"bigger": True}),
    ("smaller numbers please", "change", {"smaller": True}),
    ("same question with different numbers", "change", {"fresh": True}),
    ("I want to visualize it", "visualize", {"text": "I want to visualize it"}),
    ("show me 7 rows of 7 hearts", "draw", {"size": (7, 7)}),
    ("show (3, -2) on the grid", "draw", {"point": (3, -2)}),
    ("show me a 3 by 8 rectangle", "draw", {"size": (3, 8)}),
    ("draw it with red balloons", "draw", {"item": BALLOONS, "colour": RED}),
    ("draw a number line", "draw", {"number_line": True}),
    ("make the tiles blue", "look", {"colour": BLUE}),
    ("put sandwiches in the piles", "look", {"own_items": True}),
    ("is it 81?", "answer", {"value": "81"}),
    ("the answer is 64", "answer", {"value": "64"}),
    ("where am I", "where", {}),
    ("go back a level", "prev", {}),
    ("can you play a song", "cant", {"cant": "I can't play music here"}),
    ("print this", "cant", {"cant": "I can't print from here"}),
    ("explain in hindi", "language", {"lang": "Hindi"}),
    ("another example adding three negative numbers", "several_negatives", {"k": 3}),
    ("make it about superman", "change", {"not_allowed": "Superman"}),
    ("put it in a football stadium", "change", {"place": "football stadium"}),
    # without 'in/about' it is read as footballs: kept exactly as the source does it
    (
        "a football stadium",
        "change",
        {"item": {"emoji": "⚽", "plural": "footballs", "one": "football"}},
    ),
    # the source reads this as a change (its CHANGE_VERB matches 'with bigger')
    ("another example with bigger numbers", "change", {"bigger": True}),
    ("I am bored", "feeling", {"feeling": "bored"}),
    ("this is too hard", "feeling", {"feeling": "hard"}),
    ("let's play", "game", {}),
    ("give me an easy one", "easier", {}),
    ("give me a word problem", "word_problem", {}),
    ("more detailed theory", "theory", {"detailed": True}),
    ("start again", "restart", {}),
    ("spot the mistake", "concept_check", {"forms": ["mistake"] * 5}),
    ("make my own question", "concept_check", {"forms": ["invent"] * 3}),
    ("give me a concept check", "concept_check", {"forms": None}),
    ("why is a square never negative", None, {}),
    ("explain again slowly", None, {}),
    ("give me 4 options", None, {}),
    ("harder", None, {}),
    ("hello", None, {}),
    ("81", None, {}),
    ("", None, {}),
]


@pytest.mark.parametrize("text, kind, slots", CASES)
def test_read(text: str, kind: str | None, slots: dict[str, Any]) -> None:
    intent = read(text)
    if kind is None:
        assert intent is None
        return
    assert intent is not None and intent.kind == kind
    for key, value in slots.items():
        assert intent.slots[key] == value


def test_bare_number_is_an_answer_only_on_a_problem() -> None:
    assert read("81", {"on_problem": True}) == Intent("answer", {"value": "81"})
    assert Intent("where").slots == {}


def test_slots_of() -> None:
    s = slots_of("Change the problem 8X8 red balloon with fairy image")
    assert s["size"] == (8, 8) and s["item"] == BALLOONS and s["deco"] == "🧚"
    assert slots_of("−8 + 5")["nums"] == [-8, 5]
    assert slots_of("7 rows of 9")["size"] == (7, 9)
    assert slots_of("hello") == {}


def test_objects_in_keeps_order_and_drops_repeats() -> None:
    found = objects_in("stars, a balloon and more stars")
    assert [(w, plural) for w, _, plural, _ in found] == [
        ("stars", "stars"),
        ("balloon", "balloons"),
    ]
    assert objects_in("nothing here") == []


def test_colour_in() -> None:
    assert colour_in("Sky Blue tiles") == ("sky blue", COLOURS["sky blue"])
    assert colour_in("five oranges") is None
    assert colour_in("orange tiles") == ("orange", COLOURS["orange"])
    assert colour_in("plain tiles") is None


def test_fix_typos() -> None:
    assert fix_typos("plz chnage the probelm") == "please change the problem"
    assert fix_typos("erd tils") == "red tiles"
