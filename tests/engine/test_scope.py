"""Is a message about maths."""

import random

import pytest

from app.features.engine.scope import OPENERS, classify, interest, redirect


@pytest.mark.parametrize(
    "text",
    [
        "tell me a joke",
        "who won the IPL yesterday",
        "what is the capital of France",
        "write my English essay",
        "sing me a song",
        "who is Shah Rukh Khan",
        "lets play free fire",
        "help me with my history homework",
    ],
)
def test_off_topic(text: str) -> None:
    assert classify(text) == "off_topic"


@pytest.mark.parametrize(
    "text",
    [
        "what is a negative number?",
        "is -5 bigger than -2",
        "what is pythagoras theorem",
        "explain square roots",
        "tell me a maths joke about numbers",
        "what are coordinates used for",
    ],
)
def test_maths(text: str) -> None:
    assert classify(text) == "maths"


def test_unclear_and_maybe() -> None:
    for t in ["why?", "I don't get it", "how is this used in cricket?", ""]:
        assert classify(t) in ("maths", "unclear"), t
    assert classify("my grandmother visited us yesterday evening") == "off_topic_maybe"


def test_interest() -> None:
    assert interest("Who won the IPL?") == "cricket"
    assert interest("free fire tips") == "gaming"
    assert interest("hello there") is None


def test_redirect_tiers() -> None:
    rng = random.Random(1)
    q = {"question": "What is 9 × 9?"}
    mission = " Your problem is waiting: **What is 9 × 9?**"
    cricket = redirect("who won the IPL yesterday?", q, rng)
    assert cricket.split(" But")[0] in OPENERS
    assert "make it about cricket" in cricket and cricket.endswith(mission)
    assert "AI video" in redirect("I am bored", q, rng)
    assert "**history** teacher" in redirect("help me with my history homework", q, rng)
    assert "little break" in redirect("tell me a joke", {**q, "off_streak": 2}, rng)
    assert redirect("do my assignment", None, rng).startswith("I can only help with the maths part")
    assert redirect("tell me a joke", None, rng).endswith(
        "Ask me anything about numbers, squares or coordinates!"
    )
    assert redirect("tell me a joke", None)
