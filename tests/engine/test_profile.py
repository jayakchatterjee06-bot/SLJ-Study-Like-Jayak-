import json
import re
from typing import Any

import pytest

from app.features.engine.profile import (
    FEELINGS,
    SCENARIOS,
    TRAITS,
    Profile,
    Trait,
)

CLINICAL = re.compile(
    r"anxi|disorder|adhd|dyslexi|dyscalculia|diagnos|syndrome|deficit|therap|\bIQ\b|score|trait|"
    r"test[_ ]worry|growth[_ ]mindset|\d\.\d",
    re.I,
)


def send(p: Profile, event: str, **data: Any) -> None:
    p.apply({"type": event, "data": data})


def test_profile_scoring() -> None:
    p = Profile()
    send(p, "backpack", items=["bat", "guitar"])
    send(p, "hint_open", kind="video", order=1)
    send(p, "machine", action="gears")
    assert p.story_key() == "cricket" and p.modality_pref() == "video"
    assert p.thinking_style() == "analytical"
    send(p, "scenario", item="quiz", choice="hide")
    assert p.trait("test_worry") is None
    send(p, "scenario", item="quiz", choice="butterflies")
    worry = p.trait("test_worry")
    assert worry is not None and worry >= 0.6


def test_deck_answers_count_double() -> None:
    p = Profile()
    send(p, "scenario", item="quiz", choice="butterflies", weight=2)
    assert p.trait("test_worry") is not None


def test_trait_average_and_confidence() -> None:
    t = Trait()
    assert t.score == 0.5 and t.conf == 0.0
    t.add(1.0, 2)
    t.add(0.0, 2)
    assert t.score == 0.5 and t.conf == 1.0


def test_player_crew_and_grade_events() -> None:
    p = Profile()
    send(
        p,
        "player",
        name="  Riya  ",
        age="13",
        grade="8",
        board="ICSE",
        language="Hinglish",
        guide="byte",
        primary="#000000",
        accent="",
    )
    assert (p.nickname, p.age, p.grade, p.board, p.language) == ("Riya", 13, 8, "ICSE", "Hinglish")
    assert p.companion == "byte" and p.colors == {"primary": "#000000", "accent": "#ffb020"}
    send(p, "player", board="Mars", language="Klingon")
    assert (p.board, p.language) == ("ICSE", "Hinglish")
    send(p, "crew", nickname="A very long nickname indeed", companion="nova")
    assert p.nickname == "A very long nick" and p.companion == "nova"
    send(p, "grade", grade=9)
    assert p.grade == 9 and p.age_years() == 13
    assert Profile(grade=7).age_years() == 12


def test_interest_events() -> None:
    p = Profile()
    send(p, "backpack", items=["telescope", "unknown"], extra_tags=["art"])
    send(p, "this_or_that", picked="music", ms=900)
    send(p, "worlds", picked=["cooking", "space"])
    assert p.tags == {"space": 1.75, "art": 0.6, "music": 0.75, "cooking": 0.9}
    assert p.top_tags(2) == ["space", "cooking"]
    assert p.story_key() == "space"
    p.story_override = "art"
    assert p.story_key() == "art"
    assert Profile().story_key() == "movies"


def test_learning_events() -> None:
    p = Profile()
    send(p, "hint_open", kind="interactive", order=2)
    send(p, "hint_open", kind="video", w=3)
    assert p.modality["interactive"] == 1.6 and p.modality_pref() == "video"
    send(p, "machine", action="predict", pause_ms=5000, tries_before=1)
    assert p.thinking["logical"] == 2.5 and p.thinking["reflective"] == 2.0
    send(p, "format", kind="board")
    assert p.formats == {"board": 1} and p.modality["interactive"] == pytest.approx(2.4)
    send(p, "reading", style="full", ms=80000, picked=True)
    assert p.reading["full"] == pytest.approx(2.8)
    send(p, "reading", style="nope", ms=80000)
    assert set(p.reading) == {"notes", "full", "examples"}
    send(p, "social", choice="team")
    assert p.social == "team"
    send(p, "spice", level=3, mood="bold")
    assert p.spice == 3 and p.mood == "bold"
    send(p, "lesson", retry_after_wrong=True, opened_twist=True)
    assert p.traits["persistence"].wtot == 0.5 and p.traits["curiosity"].wtot == 0.5


def test_scenario_friends_feeling_and_practice_events() -> None:
    p = Profile()
    for item, choices in SCENARIOS.items():
        for choice in choices:
            send(p, "scenario", item=item, choice=choice)
    assert p.social == "team" and p.feedback_pref() in ("hint", "show", "try")
    send(p, "two_friends", value=-1, weight=2)
    send(p, "friends", topic="help", value=0.7)
    assert p.help_style == "solo"
    send(p, "friends", topic="help", value=-0.7)
    assert p.help_style == "asks"
    send(p, "friends", topic="value", value=-1)
    for choice in FEELINGS:
        send(p, "feeling", choice=choice, themes=["tests", "too fast"])
    assert p.feeling == "stressful" and p.feeling_themes == ["tests", "too fast"]
    send(p, "insight", label="Squares grow by odd numbers")
    send(p, "insight", label="Squares grow by odd numbers")
    assert p.insights == ["Squares grow by odd numbers"]
    send(p, "practice", concept="sq_area", correct=True)
    send(p, "practice", concept="sq_area", correct=False)
    assert p.practice == {"sq_area": [1, 2]}


def test_counting_events() -> None:
    p = Profile()
    send(p, "off_topic")
    send(p, "skipped_level", title="Square Roots")
    send(p, "skipped_level", title="Square Roots")
    send(p, "setup", path="quick")
    send(p, "bonus")
    p.apply({"type": "noop", "data": None})
    assert (p.off_topic, p.skipped, p.setup, p.bonus, p.events) == (
        1,
        ["Square Roots"],
        "quick",
        1,
        6,
    )


def test_to_dict_is_json_and_leaves_the_profile_alone() -> None:
    p = Profile()
    send(p, "backpack", items=["bat"])
    d = p.to_dict()
    assert json.loads(json.dumps(d)) == d
    assert d["story"] == "cricket" and d["interests"][0] == {
        "tag": "cricket",
        "label": "cricket",
        "w": 1.0,
    }
    assert set(d["traits"]) == set(TRAITS)
    assert sum(d["modality"].values()) == pytest.approx(1, abs=0.01)


def _card_is_kind(card: list[str]) -> None:
    for line in card:
        assert not CLINICAL.search(line), line


def test_parent_card_is_plain_language_without_scores() -> None:
    _card_is_kind(Profile().parent_card())
    for value in (0.0, 1.0):
        p = Profile()
        send(p, "backpack", items=["bat", "guitar", "rocket"])
        for trait in TRAITS:
            p.traits[trait].add(value, 3)
        for feeling in FEELINGS:
            send(p, "feeling", choice=feeling, themes=["tests"])
        send(p, "friends", topic="help", value=0.9)
        send(p, "insight", label="Squares grow by odd numbers")
        send(p, "format", kind="textbook")
        send(p, "reading", style="examples", ms=90000, picked=True)
        for cid in ("sq_area", "co_mid"):
            send(p, "practice", concept=cid, correct=True)
            send(p, "practice", concept=cid, correct=cid == "sq_area")
        for _ in range(3):
            send(p, "off_topic")
        send(p, "skipped_level", title="Roots")
        send(p, "setup", path="quick")
        send(p, "bonus")
        card = p.parent_card()
        _card_is_kind(card)
        text = " ".join(card)
        assert "cricket" in text and "examples before the rule" in text
        assert "odd numbers" in text and "3 of 4 questions right" in text
        assert "Strongest: squaring a number" in text
        assert "1 optional bonus question later" in text
