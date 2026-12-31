import json
import random
from collections.abc import Callable
from typing import Any

import pytest

from app.features.engine import content, generator
from app.features.engine.concepts import SPECS
from app.features.engine.llm import ModelError
from app.features.engine.profile import Profile

STORY_KINDS = [cid for cid in SPECS if cid != "ai_multi"]  # ai_multi has no story templates
WORLDS = list(content.stories())


class FakeModel:
    def __init__(self, reply: Callable[[str], str]) -> None:
        self.reply = reply
        self.calls: list[tuple[str, str, int, bool]] = []

    def complete(self, system: str, user: str, *, max_tokens: int = 700, json: bool = False) -> str:
        self.calls.append((system, user, max_tokens, json))
        return self.reply(system)


def says(data: dict[str, Any]) -> FakeModel:
    return FakeModel(lambda _system: json.dumps(data))


def busy(_system: str) -> str:
    raise ModelError("busy")


def _carries(story: dict[str, Any], need: list[int]) -> None:
    found = content.numbers_in(f"{story['story']} {story['question']}")
    assert all(x in found for x in need), (story, need)
    assert all(x in need or x == 0 for x in found), (story, need)


@pytest.mark.parametrize("cid", STORY_KINDS)
def test_offline_story_carries_exactly_the_numbers(cid: str) -> None:
    for world in WORLDS:
        profile = Profile(story_override=world)
        for seed in range(12):
            g = generator.generate(cid, profile, rng=random.Random(seed))
            assert g["source"] == "template" and g["cid"] == cid
            assert g["notes"][-1].startswith("Offline mode")
            assert "{" not in g["story"] + g["question"]
            _carries(g, SPECS[cid].story_numbers(g["params"]))


def test_keep_avoid_and_nickname_on_screen() -> None:
    profile = Profile()
    first = generator.generate("sq_area", profile, rng=random.Random(1))
    again = generator.generate(
        "sq_area", profile, rng=random.Random(2), keep=first["params"], avoid=first["template"]
    )
    assert again["params"] == first["params"] and again["template"] != first["template"]
    assert generator.fill("{nick} has {missing}", {"nick": "Riya"}) == "Riya has {missing}"


GOOD = {
    "emoji": "🏏",
    "item": "cricket bat",
    "unit": "tiles",
    "unit_one": "tile",
    "story": "The players tile a square stage with 7 tiles on each side.",
    "question": "How many tiles cover it?",
}


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"emoji": "bat"}, "emoji is not a single picture"),
        ({"item": "a very long cricket bat"}, "item name"),
        ({"story": "A square stage is ready."}, "missing a number"),
        (
            {"story": "A stage has 7 tiles a side and 49 lights."},
            "extra numbers (could leak the answer)",
        ),
        ({"story": "A stage with 7 tiles a side " + "and more " * 40}, "too long"),
        ({"story": "A stage with 7 tiles " + "so very " * 13 + "big."}, "sentence too long"),
        ({"question": "Count the tiles."}, "question format"),
        ({"story": "A war memorial has 7 tiles on each side."}, "unsafe wording"),
        ({"question": "What is your school and how many tiles?"}, "unsafe wording"),
    ],
)
def test_validate_rejects(change: dict[str, str], reason: str) -> None:
    assert generator.validate(GOOD, "sq_area", {"n": 7}) == (True, "")
    assert generator.validate({**GOOD, **change}, "sq_area", {"n": 7}) == (False, reason)


def test_validate_missing_fields_and_leaked_point() -> None:
    assert generator.validate({}, "sq_area", {"n": 7}) == (False, "missing fields")
    ok, why = generator.validate(
        {"emoji": "📍", "item": "flag", "story": "The flag is at (2, 3).", "question": "Where?"},
        "co_read",
        {"x": 2, "y": 3},
    )
    assert not ok and why


def test_ai_story_accepted() -> None:
    model = says(GOOD)
    g = generator.generate("sq_area", Profile(), model, random.Random(1), keep={"n": 7})
    assert g["source"] == "ai" and g["story"] == GOOD["story"] and g["unit"] == "tiles"
    assert g["params"] == {"n": 7} and "written live by AI" in g["notes"][0]
    assert model.calls[0][2:] == (350, True)
    g = generator.generate(
        "sq_area", Profile(), says({**GOOD, "unit": "2 tiles"}), random.Random(1), keep={"n": 7}
    )
    assert "unit" not in g and "unit_one" not in g


@pytest.mark.parametrize(
    "reply,note",
    [
        (
            lambda _s: json.dumps({**GOOD, "story": "7 tiles a side, 49 in all."}),
            "AI story rejected",
        ),
        (busy, "AI unavailable (ModelError)"),
        (lambda _s: "not json", "AI unavailable (AttributeError)"),
    ],
)
def test_bad_ai_story_falls_back_to_the_template(reply: Callable[[str], str], note: str) -> None:
    g = generator.generate("sq_area", Profile(), FakeModel(reply), random.Random(1), keep={"n": 7})
    assert g["source"] == "template" and g["notes"][0].startswith(note)
    _carries(g, [7])


def test_prompt_follows_language_theme_and_old_story() -> None:
    model = FakeModel(lambda _s: "not json")
    profile = Profile(language="Bengali", grade=7)
    generator.generate(
        "int_add", profile, model, random.Random(1), theme_hint="a zoo", avoid_story="A lift."
    )
    system = model.calls[0][0]
    assert "Bengali" in system and "a zoo" in system and system.endswith("A lift.")


def test_compose_chooses_a_shape() -> None:
    reply = {**GOOD, "shape": "sq_area", "numbers": [7], "why": "something new"}
    model = says(reply)
    got = generator.compose(
        ["sq_area", "sq_units"], Profile(), model, random.Random(1), 2, [], [], "a new one"
    )
    assert got is not None and got["cid"] == "sq_area" and got["params"] == {"n": 7}
    assert got["source"] == "ai" and "(something new)" in got["notes"][0]
    assert model.calls[0][2:] == (500, True)
    g = generator.generate(
        "sq_units", Profile(), says(reply), random.Random(1), choices=["sq_area"]
    )
    assert g["cid"] == "sq_area"


@pytest.mark.parametrize(
    "change", [{"shape": "co_mid"}, {"numbers": [99]}, {"story": "No numbers here."}]
)
def test_compose_rejects(change: dict[str, Any]) -> None:
    reply = {**GOOD, "shape": "sq_area", "numbers": [7], **change}
    assert (
        generator.compose(["sq_area"], Profile(), says(reply), random.Random(1), 2, [], []) is None
    )
    g = generator.generate("sq_area", Profile(), says(reply), random.Random(1), choices=["sq_area"])
    assert g["notes"][0] == "AI's question didn't pass the checks, so the engine chose one"


def test_compose_without_a_model_or_with_a_busy_one() -> None:
    assert generator.compose(["sq_area"], Profile(), None, random.Random(1), 2, [], []) is None
    g = generator.generate(
        "sq_area", Profile(), FakeModel(busy), random.Random(1), choices=["sq_area"]
    )
    assert g["notes"][0] == "AI question designer unavailable (ModelError), so the engine chose one"
    assert g["source"] == "template"


def test_the_nickname_is_never_sent_to_the_model() -> None:
    profile = Profile(nickname="Zyxwvu")
    model = FakeModel(lambda _s: "not json")
    for cid in STORY_KINDS:
        generator.generate(cid, profile, model, random.Random(1), choices=[cid])
    assert len(model.calls) == 2 * len(STORY_KINDS)
    for system, user, _, _ in model.calls:
        assert "Zyxwvu" not in system and "Zyxwvu" not in user
        assert "nickname" not in user
    assert model.calls[0][1] == "{}"
    assert set(json.loads(model.calls[1][1])) == {"numbers", "example_templates"}
