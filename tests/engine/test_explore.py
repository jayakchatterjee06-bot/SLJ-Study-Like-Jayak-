"""The Idea lab registry: every idea is complete, answers what it suggests, and marks its try-its."""

import random
from typing import Any

import pytest

from app.features.engine import explore, formats

IDEAS = explore.IDEAS
# the ends of each picture's sliders
EDGES: dict[str, list[dict[str, Any]]] = {
    "cubes": [{"n": 1}, {"n": 10}],
    "powers": [{"base": 2, "exp": 1}, {"base": 10, "exp": 10}],
    "triplets": [{"m": 2, "n": 1, "k": 1}, {"m": 6, "n": 5, "k": 3}],
    "roots": [{"N": 2}, {"N": 200}],
    "negneg": [{"b": -9}, {"b": -1}],
    "distance": [{"x1": -6, "y1": -6, "x2": 6, "y2": 6}, {"x1": 0, "y1": 0, "x2": 0, "y2": 0}],
}


def test_the_registry_is_the_six_ideas() -> None:
    assert list(IDEAS) == ["cubes", "powers", "triplets", "roots", "negneg", "distance"]
    assert set(IDEAS) == explore.VISUALS == set(EDGES)


@pytest.mark.parametrize("iid", list(IDEAS))
def test_audit_is_clean(iid: str) -> None:
    assert explore.audit_idea(IDEAS[iid]) == []


@pytest.mark.parametrize("iid", list(IDEAS))
def test_engine_answers_every_suggestion_and_example(iid: str) -> None:
    idea = IDEAS[iid]
    for q in [*idea.suggest, *idea.examples]:
        got = idea.answer(q, idea.defaults)
        assert got and got[0], q
    for example in idea.examples:
        assert idea.detect(example), example


@pytest.mark.parametrize("iid", list(IDEAS))
def test_facts_for_default_and_edge_slider_values(iid: str) -> None:
    idea = IDEAS[iid]
    for params in [idea.defaults, *EDGES[iid]]:
        lines = idea.facts(explore.clean_params(idea, params))
        assert lines and all(isinstance(x, str) and x for x in lines)


@pytest.mark.parametrize("iid", list(IDEAS))
def test_every_try_it_maker_gives_a_markable_question(iid: str) -> None:
    idea = IDEAS[iid]
    for maker in idea.tries:
        for seed in range(20):
            it = maker(random.Random(seed))
            assert it is not None
            res = formats.mark(it, it["_answer"])
            assert res["ok"] and res["why"], (iid, it)
            assert not any(k.startswith("_") for k in formats.public(it))


@pytest.mark.parametrize("iid", list(IDEAS))
def test_try_item_is_tagged_with_its_idea(iid: str) -> None:
    for seed in range(10):
        it = explore.try_item(IDEAS[iid], random.Random(seed))
        assert it and it["idea"] == iid and it["tag"] == IDEAS[iid].title


def test_clean_params_clamps_and_ignores_strangers() -> None:
    idea = IDEAS["distance"]
    got = explore.clean_params(idea, {"x1": -999, "y1": 999, "x2": "7", "y2": "x", "z": 1})
    assert got == {"x1": -50, "y1": 400, "x2": 7, "y2": 3}
    assert explore.clean_params(idea, None) == idea.defaults
    assert explore.clean_params(idea, {"x1": None})["x1"] == -1
    assert idea.defaults == {"x1": -1, "y1": -1, "x2": 2, "y2": 3}


def test_values_inside_the_clamp_but_off_the_sliders_still_raise() -> None:
    """Kept from the source: clean_params allows -50..400, which two pictures cannot draw."""
    roots, powers = IDEAS["roots"], IDEAS["powers"]
    with pytest.raises(ValueError):
        roots.facts(explore.clean_params(roots, {"N": -1}))
    with pytest.raises(ZeroDivisionError):
        powers.facts(explore.clean_params(powers, {"base": 0, "exp": -1}))


def test_ideas_are_recognised_and_ordinary_lesson_questions_are_not() -> None:
    for text, grade, iid in [
        ("is there any pattern in cube?", 8, "cubes"),
        ("why is negative times negative positive", 7, "negneg"),
        ("distance between (1,2) and (4,6)", 9, "distance"),
    ]:
        found = explore.detect(text, grade)
        assert found and found.id == iid
    for plain in (
        "what is a square root?",
        "square root of 49",
        "give me a hint",
        "make it about football",
        "what is 7 squared",
    ):
        assert explore.detect(plain, 8) is None, plain


@pytest.mark.parametrize(
    "iid,question,want",
    [
        ("cubes", "what is the cube of 7?", "343"),
        ("cubes", "is 343 the cube of 7?", "Yes"),
        ("cubes", "is 9 a cube", "not"),
        ("cubes", "cube root of 343", "**7**"),
        ("powers", "which is bigger, 2^10 or 10^2?", "1024"),
        ("powers", "which is bigger, 3^2 or 2^3?", "3^2"),
        ("powers", "why is anything to the power 0 equal to 1?", "**1**"),
        ("negneg", "what about three negatives?", "odd"),
        ("negneg", "why is (-3) x (-2) positive?", "pattern"),
        ("roots", "why does √2 never end?", "irrational"),
        ("distance", "is the diagonal shorter than across and up?", "shorter"),
        ("distance", "how far from (0,0) to (3,4)", "**5**"),
        ("triplets", "is 5, 12, 13 a triplet", "Yes"),
        ("triplets", "is 5, 12, 14 a triplet", "No"),
    ],
)
def test_engine_answers_are_right(iid: str, question: str, want: str) -> None:
    got = IDEAS[iid].answer(question, IDEAS[iid].defaults)
    assert got and want in got[0], got


def test_answers_move_the_picture_when_they_can() -> None:
    def params(iid: str, question: str) -> dict[str, Any]:
        got = IDEAS[iid].answer(question, IDEAS[iid].defaults)
        assert got and got[1] is not None
        return got[1]

    hyp = params("triplets", "what is the hypotenuse if the sides are 6 and 8?")
    assert hyp == {"m": 2, "n": 1, "k": 2}
    assert explore.tri_from(params("triplets", "is 5, 12, 13 a triplet?")) == (5, 12, 13)
    assert params("cubes", "what is the cube of 7?") == {"n": 7}
    assert params("roots", "square root of 50") == {"N": 50}


def test_cards_put_the_childs_class_first() -> None:
    cards = explore.ideas_for(7)
    assert [c["id"] for c in cards[:2]] == ["powers", "negneg"] and len(cards) == len(IDEAS)
    assert all(c["facts"] and c["suggest"] for c in cards)
