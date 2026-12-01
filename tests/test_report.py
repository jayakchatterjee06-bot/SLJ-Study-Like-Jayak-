from app.features.reports.curve import Attempt, build_curve, build_report

LABELS = {"square_as_double": "Treats n² as n × 2."}


def session(sid: str, day: int, firsts: list[bool], tag: str = "", hints: int = 0) -> list[Attempt]:
    return [
        Attempt(
            sid, f"q{i}", ok, 1, hints, (tag,) if tag and not ok else (), f"2026-12-0{day}T10:00"
        )
        for i, ok in enumerate(firsts)
    ]


def report_for(attempts: list[Attempt]) -> dict:  # type: ignore[type-arg]
    points = build_curve(attempts)
    return {"points": points, **build_report(attempts, points, LABELS)}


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
    assert result["headline"].startswith("Moving up")
    assert len(result["improved"]) == 2


def test_a_dip_is_framed_as_one_session_not_the_learner() -> None:
    attempts = session("a", 1, [True, True, True, True]) + session(
        "b", 2, [False, False, True, True]
    )
    result = report_for(attempts)
    assert result["headline"].startswith("A dip")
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
