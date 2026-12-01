"""HTTP API. Thin layer: validates input, calls the feature services, shapes output."""

from functools import lru_cache
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.features.curriculum.loader import get_square_numbers
from app.features.curriculum.models import AssessmentItem, Lesson
from app.features.interactive_models import long_division as ld
from app.features.lesson_runtime import machine
from app.features.practice import service as practice
from app.features.reports.curve import Attempt, build_curve, build_report
from app.features.tutor.port import AttemptSummary, Turn, TutorContext, TutorPort
from app.features.tutor.service import (
    answer_question,
    build_adapter,
    evaluate_typed_approach,
)

router = APIRouter(prefix="/api")


def _item(item_id: str) -> AssessmentItem:
    item = get_square_numbers().concept.item(item_id)
    if item is None:
        raise HTTPException(404, "unknown question")
    return item


# ---- lessons ------------------------------------------------------------------------------
def _lesson_summary(lesson: Lesson) -> dict[str, Any]:
    return {
        "id": lesson.id,
        "title": lesson.title,
        "summary": lesson.summary,
        "prerequisites": lesson.prerequisites,
        "estimated_minutes": lesson.estimated_minutes,
    }


@router.get("/lessons")
def list_lessons() -> dict[str, Any]:
    concept = get_square_numbers().concept
    waiting = {
        p.id: sum(1 for i in concept.items if i.group == p.id and i.role == "practice")
        for p in concept.planned_lessons
    }
    return {
        "title": concept.title,
        "lessons": [_lesson_summary(lesson) for lesson in concept.lessons],
        "planned": [
            {"id": p.id, "title": p.title, "summary": p.summary, "questions_waiting": waiting[p.id]}
            for p in concept.planned_lessons
        ],
    }


@router.get("/lessons/{lesson_id}")
def get_lesson(lesson_id: str) -> dict[str, Any]:
    concept = get_square_numbers().concept
    lesson = concept.lesson(lesson_id)
    if lesson is None:
        raise HTTPException(404, "unknown lesson")
    predict, apply = _item(lesson.predict_item), _item(lesson.apply_item)
    return {
        **_lesson_summary(lesson),
        "objectives": lesson.objectives,
        "mental_model": concept.mental_model,
        "interactive": lesson.interactive,
        "interactive_config": lesson.interactive_config,
        "stages": [s.model_dump() for s in lesson.stages],
        "predict_item": practice.public_item(predict),
        "apply_item": practice.public_item(apply),
        "state": _state_body(machine.LessonState()),
    }


def _state_body(state: machine.LessonState) -> dict[str, Any]:
    return {
        "state": state.model_dump(),
        "can_advance": machine.can_advance(state),
        "gate_hint": machine.gate_hint(state),
    }


class TransitionRequest(BaseModel):
    state: machine.LessonState
    event: machine.Event


@router.post("/lessons/transition")
def lesson_transition(request: TransitionRequest) -> dict[str, Any]:
    try:
        new_state = machine.apply_event(request.state, request.event)
    except machine.InvalidTransition as error:
        raise HTTPException(409, str(error)) from error
    return _state_body(new_state)


# ---- interactive models ----------------------------------------------------------------------
@router.get("/models/long-division")
def long_division_steps(
    n: Annotated[str, Query(max_length=20)], extra_pairs: Annotated[int, Query(ge=0, le=2)] = 0
) -> dict[str, Any]:
    try:
        result = ld.long_division(n, extra_pairs)
    except ld.InvalidNumber as error:
        raise HTTPException(422, str(error)) from error
    return {
        "number": result.number,
        "pairs": result.pairs,
        "root": result.root,
        "remainder": result.remainder,
        "exact": result.exact,
        "steps": [
            {"text": step.text, "quotient": step.quotient, "remainder": step.remainder}
            for step in result.steps
        ],
    }


# ---- practice -----------------------------------------------------------------------------
@router.get("/practice/sets")
def practice_sets() -> dict[str, Any]:
    return {"sets": practice.set_list(get_square_numbers().concept)}


@router.get("/practice/items")
def practice_items(group: str = "squares") -> dict[str, Any]:
    items = [
        i for i in get_square_numbers().concept.items if i.role == "practice" and i.group == group
    ]
    if not items:
        raise HTTPException(404, "unknown set")
    return {"items": [practice.public_item(i) for i in items]}


class ExplainRequest(BaseModel):
    item_id: str
    kind: Literal["idea", "intuition"]


@router.post("/practice/explain")
def practice_explain(request: ExplainRequest) -> dict[str, str]:
    return practice.explain(_item(request.item_id), request.kind)


class CheckRequest(BaseModel):
    item_id: str
    response: Annotated[str, Field(max_length=40)]


@router.post("/practice/check")
def practice_check(request: CheckRequest) -> dict[str, Any]:
    return practice.check(_item(request.item_id), request.response)


class HintRequest(BaseModel):
    item_id: str
    level: Annotated[int, Field(ge=1, le=10)]


@router.post("/practice/hint")
def practice_hint(request: HintRequest) -> dict[str, Any]:
    body = practice.hint(_item(request.item_id), request.level)
    if body is None:
        raise HTTPException(404, "no such hint")
    return body


class SolutionRequest(BaseModel):
    item_id: str


@router.post("/practice/solution")
def practice_solution(request: SolutionRequest) -> dict[str, str]:
    return practice.solution(_item(request.item_id))


# ---- tutor --------------------------------------------------------------------------------
class AttemptIn(BaseModel):
    item_id: Annotated[str, Field(max_length=40)]
    correct: bool
    hints_used: Annotated[int, Field(ge=0, le=10)] = 0
    misconception_tags: Annotated[list[str], Field(max_length=4)] = []


class TurnIn(BaseModel):
    role: Literal["learner", "tutor"]
    text: Annotated[str, Field(max_length=500)]


class TutorRequest(BaseModel):
    message: Annotated[str, Field(max_length=2000)]  # scope check rejects over-long messages
    screen: Literal["lesson", "practice"]
    stage: str | None = None
    lesson_id: Annotated[str, Field(max_length=40)] | None = None
    item_id: str | None = None
    hints_used: Annotated[int, Field(ge=0, le=10)] = 0
    item_state: Literal["open", "solved", "revealed"] = "open"
    current_n: Annotated[int, Field(ge=1, le=15)] | None = None
    recent_attempts: Annotated[list[AttemptIn], Field(max_length=5)] = []
    history: Annotated[list[TurnIn], Field(max_length=4)] = []


@lru_cache
def _adapter(provider: str, key_present: bool, model: str) -> TutorPort:
    return build_adapter(get_settings())


def get_adapter(settings: Annotated[Settings, Depends(get_settings)]) -> TutorPort:
    return _adapter(settings.tutor_provider, settings.gemini_key_configured, settings.gemini_model)


def _tutor_context(request: TutorRequest) -> TutorContext:
    concept = get_square_numbers().concept
    item = concept.item(request.item_id) if request.item_id else None
    lesson = concept.lesson(request.lesson_id or (item.group if item else ""))
    return TutorContext(
        topic=lesson.title if lesson else concept.title,
        chapter=concept.title,
        objective=lesson.objectives[0] if lesson else concept.objectives[0],
        mental_model=concept.mental_model,
        screen=request.screen,
        stage=request.stage,
        item=item,
        hints_used=request.hints_used,
        answer_allowed=request.item_state in ("solved", "revealed"),
        current_n=request.current_n,
        recent_attempts=tuple(
            AttemptSummary(a.item_id, a.correct, a.hints_used, tuple(a.misconception_tags))
            for a in request.recent_attempts
        ),
        history=tuple(Turn(t.role, t.text) for t in request.history),
    )


@router.post("/tutor")
def tutor(
    request: TutorRequest, adapter: Annotated[TutorPort, Depends(get_adapter)]
) -> dict[str, Any]:
    concept = get_square_numbers().concept
    item = concept.item(request.item_id) if request.item_id else None
    lesson_id = request.lesson_id or (item.group if item else None)
    outcome = answer_question(
        request.message, _tutor_context(request), adapter, concept.notes, lesson_id
    )
    return {
        "reply": outcome.reply,
        "mode": outcome.mode,
        "scope": outcome.scope,
        "refusal_kind": outcome.refusal_kind,
        "degraded": outcome.degraded,
    }


@router.get("/tutor/topic")
def tutor_topic(lesson_id: str | None = None) -> dict[str, str]:
    """What the tutor helps with on this screen, so the panel header can say so."""
    concept = get_square_numbers().concept
    lesson = concept.lesson(lesson_id or "")
    return {"topic": lesson.title if lesson else concept.title, "chapter": concept.title}


class ApproachRequest(BaseModel):
    item_id: str
    approach_id: Annotated[str, Field(max_length=20)] | None = None
    text: Annotated[str, Field(max_length=400)] | None = None


@router.post("/practice/approach")
def practice_approach(
    request: ApproachRequest, adapter: Annotated[TutorPort, Depends(get_adapter)]
) -> dict[str, Any]:
    """Feedback on how the learner plans to solve a question, before they answer it."""
    item = _item(request.item_id)
    if request.approach_id:
        chosen = practice.approach_choice(item, request.approach_id)
        if chosen is None:
            raise HTTPException(404, "no such approach")
        return {**chosen, "source": "authored", "degraded": False}
    if not request.text or not request.text.strip():
        raise HTTPException(422, "send an approach_id or some text")
    context = _tutor_context(TutorRequest(message=request.text, screen="practice", item_id=item.id))
    outcome = evaluate_typed_approach(request.text, context, adapter)
    best = item.thinking.best_method if item.thinking else ""
    return {
        "verdict": outcome.verdict,
        "response": outcome.response,
        "best_method": best if outcome.evaluated else "",
        "source": "ai" if outcome.evaluated else "none",
        "degraded": outcome.degraded,
    }


# ---- report -------------------------------------------------------------------------------
class ReportAttempt(BaseModel):
    session_id: Annotated[str, Field(max_length=60)]
    item_id: Annotated[str, Field(max_length=40)]
    correct: bool
    attempt_no: Annotated[int, Field(ge=1, le=50)]
    hints_used: Annotated[int, Field(ge=0, le=10)] = 0
    misconception_tags: Annotated[list[str], Field(max_length=4)] = []
    ts: Annotated[str, Field(max_length=40)]
    source: Literal["practice", "lesson"] = "practice"
    group: Annotated[str, Field(max_length=20)] = ""
    response: Annotated[str, Field(max_length=40)] = ""
    approach: Annotated[str, Field(max_length=20)] = ""


class ReportRequest(BaseModel):
    attempts: Annotated[list[ReportAttempt], Field(max_length=2000)]


@router.post("/report")
def report(request: ReportRequest) -> dict[str, Any]:
    attempts = [
        Attempt(
            a.session_id, a.item_id, a.correct, a.attempt_no, a.hints_used,
            tuple(a.misconception_tags), a.ts, a.source, a.group,
        )
        for a in request.attempts
    ]  # fmt: skip
    concept = get_square_numbers().concept
    order = [(lesson.id, lesson.title) for lesson in concept.lessons]
    points = build_curve(attempts, dict(order))
    labels = {m.id: m.summary for m in concept.misconceptions}
    return {"points": points, "report": build_report(attempts, points, labels, order)}
