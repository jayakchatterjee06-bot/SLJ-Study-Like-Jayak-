import json
from typing import Any

from app.features.engine import scenes


def tiles(x: int, y: int, w: int, h: int, **kw: Any) -> dict[str, Any]:
    return {"type": "tiles", "x": x, "y": y, "w": w, "h": h, **kw}


def test_the_checker_fixes_sums_drops_unknown_items_and_caps_sizes() -> None:
    sc = {
        "title": "Adding squares",
        "steps": [
            {"caption": "1² = 1", "add": [tiles(0, 2, 1, 1)]},
            {
                "caption": "1 + 4 = 6 and 7² = 48",
                "add": [tiles(2, 1, 2, 2, color="b"), {"type": "video"}, tiles(0, 0, 99, 3)],
            },
            {
                "caption": "",
                "add": [
                    {"type": "label", "x": 3, "y": -1, "text": "2² + 3² = 12"},
                    {"type": "arrow", "from": [0, 5], "to": [6, 5]},
                ],
            },
        ],
    }
    clean, notes = scenes.check(sc)
    assert clean
    caps = [s["caption"] for s in clean["steps"]]
    assert (
        caps[1] == "1 + 4 = 5 and 7² = 49" and clean["steps"][2]["add"][0]["text"] == "2² + 3² = 13"
    )
    assert len(clean["steps"][1]["add"]) == 1 and any("left out" in n for n in notes)


def test_the_checker_hides_the_childs_answer_and_refuses_empty_or_huge_scenes() -> None:
    sc = {"title": "x", "steps": [{"caption": "so 12 × 12 = 144", "add": [tiles(0, 0, 3, 3)]}]}
    clean, _ = scenes.check(sc, secret="144")
    assert "144" not in json.dumps(clean)
    assert scenes.check({"title": "x", "steps": [{"caption": "hi", "add": []}]})[0] is None
    big = {
        "title": "x",
        "steps": [
            {"caption": "", "add": [tiles(0, 0, 20, 20)]},
            {"caption": "", "add": [tiles(21, 0, 20, 20), tiles(42, 0, 20, 20)]},
        ],
    }
    assert scenes.check(big)[0] is None


def test_no_number_line_scene_items_in_the_squares_chapter() -> None:
    sc = {
        "title": "x",
        "steps": [
            {"caption": "", "add": [{"type": "numberline", "from": 0, "to": 10}, tiles(0, 0, 2, 2)]}
        ],
    }
    eight, _ = scenes.check(sc, grade=8)
    seven, _ = scenes.check(sc, grade=7)
    assert eight and seven
    assert [i["type"] for i in eight["steps"][0]["add"]] == ["tiles"]
    assert [i["type"] for i in seven["steps"][0]["add"]] == ["numberline", "tiles"]


def test_a_sum_at_the_end_of_a_sentence_is_checked_too() -> None:
    n: list[str] = []
    assert scenes._check_maths("Add 2²: 1 + 4 = 6.", n) == "Add 2²: 1 + 4 = 5."
    assert scenes._check_maths("So 7² = 48.", n) == "So 7² = 49."
    assert scenes._check_maths("1.5 + 1 = 2.5.", n) == "1.5 + 1 = 2.5."


def test_fraction_slash_is_not_a_false_alarm() -> None:
    notes: list[str] = []
    assert scenes._check_maths("3 ÷ 4 = 3⁄4", notes) == "3 ÷ 4 = 3/4" and not notes


def test_slj_example_scene_caption() -> None:
    sc = {
        "title": "Adding squares",
        "steps": [
            {"caption": "Add 2²: 1 + 4 = 6.", "add": [tiles(0, 0, 2, 2, color="b", label="4")]}
        ],
    }
    clean, notes = scenes.check(sc)
    assert clean and clean["steps"][0]["caption"] == "Add 2²: 1 + 4 = 5."
    assert notes == ["Scene maths corrected: 1 + 4 = 6 → 5"]


def test_every_item_kind_is_checked() -> None:
    add: list[Any] = [
        {"type": "rect", "w": 30, "h": 12, "color": "z"},
        {"type": "tri", "points": [[0, 0], [4, 0], [0, 3]]},
        {"type": "tri", "points": [[0, 0], [4, 0]]},
        {"type": "arrow", "from": None, "to": [1, 1]},
        {"type": "label", "x": 0, "y": 0, "text": " "},
        {"type": "numberline", "from": -5, "to": 5, "marks": [1, 99], "hops": [[1, 4], [1, 99]]},
        {"type": "numberline", "from": 0, "to": 100},
        {"type": "dot", "x": 2, "y": 3, "label": "<(2, 3)>"},
        {"type": "dot", "x": 2},
        "junk",
    ]
    clean, notes = scenes.check({"steps": [{"add": add}, "junk"]}, grade=7)
    assert clean and clean["title"] == "Watch it"
    items = clean["steps"][0]["add"]
    assert [i["type"] for i in items] == ["rect", "tri", "numberline", "dot"]
    assert items[0]["color"] == "a" and items[2]["marks"] == [1] and items[2]["hops"] == [[1, 4]]
    assert items[3]["label"] == "(2, 3)"
    assert notes == ["Scene: 6 item(s) the app can't draw were left out"]
    assert scenes.check(None) == (None, ["Scene refused: no steps"])


def test_the_language_teaches_the_items() -> None:
    assert '"type":"tiles"' in scenes.LANGUAGE
