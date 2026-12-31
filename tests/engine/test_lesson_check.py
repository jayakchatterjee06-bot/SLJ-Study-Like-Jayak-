import pytest

from app.features.engine import lesson_check as lc


def allow(_text: str) -> tuple[bool, str]:
    return True, ""


def test_picture_kind_by_concept_prefix() -> None:
    assert lc.picture_kind("sq_area") == "square_tiles"
    assert lc.picture_kind("int_add") == "number_line"
    assert lc.picture_kind("co_mid") == "grid_mid"
    assert lc.picture_kind("co_read") == "grid"
    assert set(lc.PICTURES) == {"square_tiles", "number_line", "grid", "grid_mid"}


@pytest.mark.parametrize(
    "expr,expected",
    [
        ("3 + 3 + 3", 9.0),
        ("(-2) × 3", -6.0),
        ("4²", 16.0),
        ("2³", 8.0),
        ("12 ÷ 4", 3.0),
        ("3 x 4", 12.0),
        ("−5 – 2", -7.0),
        ("7.", 7.0),
    ],
)
def test_value(expr: str, expected: float) -> None:
    assert lc.value(expr) == expected


@pytest.mark.parametrize("expr", ["", "abc", "2x", "1 / 0", "2^3", "+", "2³ + 1²²²", "(1 + 2"])
def test_value_refuses_non_arithmetic(expr: str) -> None:
    assert lc.value(expr) is None


def test_sums_ok() -> None:
    assert lc.sums_ok("So 3 × 3 = 9. Then 9 + 1 = 10.") == (True, ["3 × 3 = 9", "9 + 1 = 10"])
    assert lc.sums_ok("**2 + 2** = 5")[0] is False
    assert lc.sums_ok("₹5 + ₹5 = ₹10")[0] is True
    assert lc.sums_ok("1.5 + 1 = 2.5.")[0] is True
    assert lc.sums_ok("no maths here") == (True, [])
    assert lc.sums_ok("4² = 16 = 8 + 8")[0] is True


def test_picture_is_made_safe_for_the_topic() -> None:
    assert lc.picture("sq_area", {"rows": 3, "cols": 4}) == {"rows": 3, "cols": 4}
    assert lc.picture("sq_area", {"n": "3"}) == {"n": 3}
    assert lc.picture("sq_root", {"n": 3}) == {"n": 3, "N": 9}
    assert lc.picture("sq_grow", {"n": 3}) == {"n": 3, "n1": 4}
    assert lc.picture("sq_area", {"n": 13}) is None
    assert lc.picture("int_add", {"a": -3, "b": 5}) == {"a": -3, "b": 5}
    assert lc.picture("int_add", {"a": -31, "b": 5}) is None
    assert lc.picture("int_mul", {"a": 2, "b": -1}) is None
    assert lc.picture("co_read", {"x": 2, "y": -6}) == {"x": 2, "y": -6}
    assert lc.picture("co_read", {"x": 7, "y": 0}) is None
    mid = {"x1": 1, "y1": 1, "x2": 3, "y2": 5}
    assert lc.picture("co_mid", mid) == {**mid, "x": 2, "y": 3}
    assert lc.picture("co_mid", {**mid, "x2": 2}) is None
    assert lc.picture("sq_area", {}) is None
    assert lc.picture("sq_area", {"n": "three"}) is None
    assert lc.picture("sq_area", "n=3") is None


def test_size_picture_draws_the_square_the_step_names() -> None:
    assert lc.size_picture("sq_area", "A 1 by 1 square") == {"n": 1}
    assert lc.size_picture("sq_area", "3 rows of 4 tiles") == {"rows": 3, "cols": 4}
    assert lc.size_picture("sq_area", "a 1.5 by 1.5 square") is None
    assert lc.size_picture("sq_area", "3 × 3 = 9") is None
    assert lc.size_picture("sq_root", "a 3 by 3 square") is None
    assert lc.size_picture("int_add", "a 3 by 3 square") is None
    assert lc.size_picture("sq_area", "a 30 by 30 square") is None


def test_check_drops_a_step_with_a_wrong_sum() -> None:
    steps = [
        {"say": "A square of side 3.", "math": "3 × 3 = 9"},
        {"say": "Now add.", "math": "3 + 3 = 7"},
        {"say": "A bare sum", "math": "3 + 3"},
        "not a step",
        {"say": ""},
        {"say": "word " * 27},
    ]
    out = lc.check("sq_area", steps, allow)
    assert out["lines"] == ["A square of side 3. **3 × 3 = 9**"]
    assert out["dropped"] == 5
    assert out["reasons"][0].startswith("wrong sum in: Now add.")
    assert out["reasons"].count("too long") == 2
    assert out["frames"] == [{"n": 3}]  # the square the step names


def test_check_drops_a_step_that_leaks_the_answer() -> None:
    def guard(text: str) -> tuple[bool, str]:
        return ("144" not in text, "gives the answer away")

    steps = [{"say": "Twelve rows.", "picture": {"n": 3}}, {"say": "That makes 144."}]
    out = lc.check("sq_area", [*steps, {"say": "Keep going."}], guard)
    assert out["lines"] == ["Twelve rows.", "Keep going."]
    assert out["reasons"] == ["gives the answer away"]
    assert out["frames"] == [{"n": 3}, {"n": 3}]  # the last picture stays


def test_check_uses_a_drawing_only_when_it_matches_the_words() -> None:
    steps = [
        {"say": "3 rows of 4 tiles", "draw": [{"grid": [0, 0, 3, 4]}]},
        {"say": "2 rows of 5 tiles", "draw": [{"grid": [0, 0, 3, 4]}]},
    ]
    out = lc.check("sq_area", steps, allow)
    assert out["lines"] == ["3 rows of 4 tiles"] and out["dropped"] == 1
    assert out["frames"][0]["_draw"][0]["t"] == "grid"
    assert lc.check("sq_area", None, allow) == {
        "lines": [],
        "frames": [],
        "dropped": 0,
        "reasons": [],
    }


def test_scene_keeps_only_known_shapes_in_range() -> None:
    raw = {
        "draw": [
            {"grid": [0, 0, 2, 3], "colour": "Blue"},
            {"grid": [0, 0, 99, 3]},
            {"dots": [10, 10, 7], "per_row": 3},
            {"rect": [0, 0, 10, 10]},
            {"line": [0, 0, 10]},
            {"arrow": [0, 0, 10, 10]},
            {"circle": [5, 5, 0]},
            {"circle": [5, 5, 4], "color": "mauve"},
            {"wedge": [5, 5, 4, 0, 90]},
            {"polygon": [[0, 0], [1, 0], [0, 1]]},
            {"text": [1, 1, "<b>hi</b>"]},
            {"video": "x"},
            {"rect": 5},
            "junk",
        ]
    }
    sc = lc.scene(raw)
    assert sc is not None
    kinds = [s["t"] for s in sc["shapes"]]
    assert kinds == ["grid", "dots", "rect", "arrow", "circle", "wedge", "polygon", "text"]
    assert sc["grids"] == [(2, 3)] and sc["dots"] == [7]
    assert sc["shapes"][0]["colour"] == "blue" and sc["shapes"][4]["colour"] is None
    assert sc["shapes"][-1]["text"] == "bhi/b"
    assert lc.scene(None) is None and lc.scene([]) is None and lc.scene([{"nope": 1}]) is None


def test_drawing_matches_counts_items() -> None:
    sc = {"shapes": [], "grids": [], "dots": [3, 4]}
    assert lc.drawing_matches("there are 7 balls", sc) == (True, "")
    assert lc.drawing_matches("there are 3 balls", sc)[0] is True
    assert lc.drawing_matches("there are 9 balls", sc)[0] is False
    assert lc.drawing_matches("2 by 5", {"grids": [(5, 2)], "dots": []})[0] is True
    assert lc.drawing_matches("2 by 6", {"grids": [(5, 2)], "dots": []})[0] is False
