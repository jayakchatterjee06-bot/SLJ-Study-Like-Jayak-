from decimal import Decimal

import pytest

from app.features.curriculum.loader import get_square_numbers
from app.features.practice.checker import check_answer, parse_number

CONCEPT = get_square_numbers().concept


def item(item_id: str):  # type: ignore[no-untyped-def]
    found = CONCEPT.item(item_id)
    assert found is not None
    return found


@pytest.mark.parametrize(
    "text, expected",
    [("144", Decimal(144)), (" 144 ", Decimal(144)), ("144.0", Decimal(144)),
     ("1,44", Decimal(144)), ("−5", Decimal(-5)), ("abc", None), ("", None),
     ("12 squared", None), ("1e3", None), ("9" * 30, None)],
)  # fmt: skip
def test_parse_number(text: str, expected: Decimal | None) -> None:
    assert parse_number(text) == expected


def test_correct_numeric_answer_in_several_spellings() -> None:
    for text in ("144", "144.0", " 144 "):
        assert check_answer(item("sq-p3"), text).status == "correct"


def test_square_as_double_is_detected_with_visual_feedback() -> None:
    result = check_answer(item("sq-p3"), "24")
    assert result.status == "incorrect"
    assert result.misconception_tags == ("square_as_double",)
    assert result.visual == "square_vs_double"
    assert "12 × 2" in (result.feedback or "")


def test_half_instead_of_root_is_detected() -> None:
    result = check_answer(item("sq-p6"), "32")
    assert result.misconception_tags == ("halves_instead_of_root",)


def test_unknown_wrong_answer_gets_generic_feedback_without_a_tag() -> None:
    result = check_answer(item("sq-p3"), "150")
    assert result.status == "incorrect"
    assert result.misconception_tags == ()
    assert result.feedback


def test_non_numeric_input_is_invalid_not_wrong() -> None:
    assert check_answer(item("sq-p3"), "twelve").status == "invalid"


def test_multiple_choice_correct_and_tagged_wrong_options() -> None:
    assert check_answer(item("sq-p2"), "c").status == "correct"
    wrong = check_answer(item("sq-p2"), "a")
    assert wrong.misconception_tags == ("square_as_double",)
    assert check_answer(item("sq-p2"), "z").status == "invalid"


def test_corner_misconceptions_in_the_transfer_item() -> None:
    apply_item = item("sq-apply-1")
    assert check_answer(apply_item, "39").status == "correct"
    assert check_answer(apply_item, "40").misconception_tags == ("double_counted_corner",)
    assert check_answer(apply_item, "38").misconception_tags == ("missed_corner",)
