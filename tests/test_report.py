from app.features.curriculum.loader import get_square_numbers
from app.features.practice.attempt import Attempt
from app.features.reports.curve import build_curve, build_report

LABELS = {"square_as_double": "Treats n² as n × 2."}
ITEMS = {i.id: i for i in get_square_numbers().concept.items}


TITLES = {"squares": "Squares", "cubes": "Cubes"}
ORDER = [("squares", "Squares"), ("cubes", "Cubes"), ("exponents", "Exponents")]


def session(
    sid: str, day: int, firsts: list[bool], tag: str = "", hints: int = 0, group: str = "squares"
) -> list[Attempt]:
    return [
        Attempt(
            sid, f"q{i}", ok, 1, hints, (tag,) if tag and not ok else (),
            f"2026-12-0{day}T10:00", "practice", group,
        )
        for i, ok in enumerate(firsts)
    ]  # fmt: skip


def report_for(attempts: list[Attempt]) -> dict:  # type: ignore[type-arg]
    points = build_curve(attempts, TITLES, ITEMS)
    return {"points": points, **build_report(attempts, points, LABELS, ORDER)}


def test_no_attempts_gives_an_empty_state() -> None:
    result = report_for([])
    assert result["points"] == []
    assert result["headline"] == "No practice yet."


def test_short_sessions_do_not_count_as_a_point() -> None:
    assert build_curve(session("a", 1, [False, False, False])) == []


def test_single_session_is_not_called_a_trend() -> None:
    result = report_for(session("a", 1, [True, False, True, True]))
    assert len(result["points"]) == 1
    assert "3 of 4" in result["headline"]
    assert any("not a trend" in line for line in result["flat_or_dropping"])


def test_improvement_and_fewer_hints_are_reported() -> None:
    attempts = session("a", 1, [False, False, True, False], hints=2) + session(
        "b", 2, [True, True, True, False], hints=1
    )
    result = report_for(attempts)
    assert result["headline"].startswith("Squares: moving up")
    assert len(result["improved"]) == 2


def test_a_dip_is_framed_as_one_session_not_the_learner() -> None:
    attempts = session("a", 1, [True, True, True, True]) + session(
        "b", 2, [False, False, True, True]
    )
    result = report_for(attempts)
    assert result["headline"].startswith("Squares: a dip")
    assert "One session can be off" in result["flat_or_dropping"][0]


def test_repeated_misconception_becomes_a_next_step() -> None:
    attempts = session("a", 1, [False, False, True, True], tag="square_as_double") + session(
        "b", 2, [True, True, True, True]
    )
    result = report_for(attempts)
    assert "n² as n × 2" in result["next_steps"][0]


def test_a_single_wrong_answer_never_creates_a_misconception_next_step() -> None:
    result = report_for(session("a", 1, [False, True, True, True], tag="square_as_double"))
    assert "mix-up" not in " ".join(result["next_steps"])


def test_a_reload_mid_question_does_not_double_count_the_question() -> None:
    # Question 0 was tried (wrong), the page reloaded, the counter restarted, then it was right.
    attempts = [
        Attempt("s", "q0", False, 1, 0, (), "2026-12-01T10:00:00"),
        Attempt("s", "q0", True, 1, 0, (), "2026-12-01T10:00:30"),
    ] + [Attempt("s", f"q{i}", True, 1, 0, (), f"2026-12-01T10:0{i}:00") for i in range(1, 8)]
    point = build_curve(attempts)[0]
    assert point["items"] == 8 and point["first_try_correct"] == 7


def test_hints_taken_after_a_wrong_first_try_are_counted() -> None:
    attempts = [Attempt("s", f"q{i}", True, 1, 0, (), f"2026-12-01T10:0{i}:00") for i in range(3)]
    attempts += [
        Attempt("s", "q3", False, 1, 0, (), "2026-12-01T10:05:00"),
        Attempt("s", "q3", True, 2, 3, (), "2026-12-01T10:06:00"),
    ]
    assert build_curve(attempts)[0]["hints"] == 3


def test_sessions_on_different_lessons_are_not_compared_as_one_trend() -> None:
    # A strong session on squares, then a weaker FIRST session on cubes: this is not a dip.
    attempts = session("a", 1, [True, True, True, True]) + session(
        "b", 2, [False, False, True, True], group="cubes"
    )
    result = report_for(attempts)
    assert result["headline"].startswith("Cubes: first practice session")
    assert "dip" not in result["headline"]
    assert any("not a trend" in line for line in result["flat_or_dropping"])


def test_trend_uses_the_previous_session_of_the_same_lesson() -> None:
    attempts = (
        session("a", 1, [False, False, True, True])
        + session("b", 2, [True, True, True, True], group="cubes")
        + session("c", 3, [True, True, True, True])
    )
    result = report_for(attempts)
    assert result["headline"].startswith("Squares: moving up")  # 2 of 4 then 4 of 4, on squares


def test_points_carry_the_lesson_title_and_next_step_names_the_next_lesson() -> None:
    result = report_for(session("a", 1, [True, True, True, True]))
    assert result["points"][0]["topic"] == "Squares" and result["points"][0]["group"] == "squares"
    assert result["next_steps"] == ["This lesson looks solid. Next lesson to try: Cubes."]
