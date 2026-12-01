import pytest

from app.features.lesson_runtime.machine import (
    Event,
    InvalidTransition,
    LessonState,
    apply_event,
    can_advance,
)


def evidence(state: LessonState, key: str) -> LessonState:
    return apply_event(state, Event(type="evidence", key=key))  # type: ignore[arg-type,unused-ignore]


def test_cannot_leave_a_stage_without_its_evidence() -> None:
    state = LessonState()
    assert not can_advance(state)
    with pytest.raises(InvalidTransition):
        apply_event(state, Event(type="next"))


def test_full_loop_in_order_then_complete() -> None:
    state = LessonState()
    seen = [state.stage]
    for key in ("model_touched", "prediction_submitted", "contrast_viewed", None,
                "apply_resolved", None):  # fmt: skip
        if key:
            state = evidence(state, key)
        state = apply_event(state, Event(type="next"))
        seen.append(state.stage)
    assert seen[:6] == ["explore", "predict", "interact", "explain", "apply", "reflect"]
    assert state.completed


def test_back_keeps_evidence_and_is_blocked_at_the_start() -> None:
    state = evidence(LessonState(), "model_touched")
    state = apply_event(state, Event(type="next"))
    state = apply_event(state, Event(type="back"))
    assert state.stage == "explore" and "model_touched" in state.evidence
    with pytest.raises(InvalidTransition):
        apply_event(state, Event(type="back"))


def test_evidence_is_idempotent_and_restart_clears_everything() -> None:
    state = evidence(evidence(LessonState(), "model_touched"), "model_touched")
    assert state.evidence == ("model_touched",)
    assert apply_event(state, Event(type="restart")) == LessonState()
