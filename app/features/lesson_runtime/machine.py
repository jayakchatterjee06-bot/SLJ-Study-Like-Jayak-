"""Lesson state machine: Explore, Predict, Interact, Explain, Apply, Reflect.

Pure functions over an immutable state, so the browser can keep the state and the server
stays stateless. A stage can only be left forward once its evidence has been recorded.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.features.curriculum.models import LOOP_STAGES

Stage = Literal["explore", "predict", "interact", "explain", "apply", "reflect"]
EvidenceKey = Literal["model_touched", "prediction_submitted", "contrast_viewed", "apply_resolved"]

# Evidence needed to leave a stage going forward. None means the stage can be left freely.
GATES: dict[str, EvidenceKey | None] = {
    "explore": "model_touched",
    "predict": "prediction_submitted",
    "interact": "contrast_viewed",
    "explain": None,
    "apply": "apply_resolved",
    "reflect": None,
}
GATE_HINTS: dict[str, str] = {
    "explore": "Change the square to continue.",
    "predict": "Make a prediction to continue.",
    "interact": "Compare 12² with 12 × 2 to continue.",
    "apply": "Try the question to continue. Hints are there if you need them.",
}


class InvalidTransition(ValueError):
    pass


class LessonState(BaseModel):
    model_config = ConfigDict(frozen=True)

    stage: Stage = "explore"
    evidence: tuple[EvidenceKey, ...] = Field(default_factory=tuple)
    completed: bool = False


class Event(BaseModel):
    type: Literal["next", "back", "evidence", "restart", "resume"]
    key: EvidenceKey | None = None


def can_advance(state: LessonState) -> bool:
    gate = GATES[state.stage]
    return gate is None or gate in state.evidence


def gate_hint(state: LessonState) -> str | None:
    return None if can_advance(state) else GATE_HINTS.get(state.stage)


def apply_event(state: LessonState, event: Event) -> LessonState:
    index = LOOP_STAGES.index(state.stage)
    if event.type == "resume":
        return state
    if event.type == "restart":
        return LessonState()
    if event.type == "evidence":
        if event.key is None:
            raise InvalidTransition("evidence events need a key")
        if event.key in state.evidence:
            return state
        return state.model_copy(update={"evidence": (*state.evidence, event.key)})
    if event.type == "back":
        if index == 0:
            raise InvalidTransition("already at the first stage")
        return state.model_copy(update={"stage": LOOP_STAGES[index - 1], "completed": False})
    # next
    if not can_advance(state):
        raise InvalidTransition(GATE_HINTS[state.stage])
    if index == len(LOOP_STAGES) - 1:
        return state.model_copy(update={"completed": True})
    return state.model_copy(update={"stage": LOOP_STAGES[index + 1]})
