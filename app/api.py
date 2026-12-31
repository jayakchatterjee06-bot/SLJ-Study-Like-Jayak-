"""HTTP API. Thin layer: validates input, calls the feature services, shapes output."""

from functools import lru_cache
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.features.curriculum.catalog import get_catalog
from app.features.curriculum.models import AssessmentItem, Concept, Lesson
from app.features.curriculum.selection import current_pack
from app.features.engine.safety import mask_pii
from app.features.interactive_models import long_division as ld
from app.features.lesson_runtime import machine
from app.features.mastery import placement
from app.features.mastery.engine import LessonMastery, lesson_mastery
from app.features.mastery.recommend import Recommendation, next_step, recommend_for
from app.features.mastery.selection import plan_practice
from app.features.practice import service as practice
from app.features.practice.attempt import Attempt
from app.features.reports.curve import build_curve, build_report, catches_summary
from app.features.reports.insights import build_insights
from app.features.tutor import actions
from app.features.tutor.port import AttemptSummary, Turn, TutorContext, TutorPort
from app.features.tutor.scope import Verdict, classify
from app.features.tutor.service import (
    answer_question,
    build_adapter,
    evaluate_typed_approach,
)

router = APIRouter(prefix="/api")


def _item(item_id: str) -> AssessmentItem:
    item = current_pack().concept.item(item_id)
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
    concept = current_pack().concept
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
    concept = current_pack().concept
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


# ---- catalogue (home page) ---------------------------------------------------------------
@router.get("/catalog")
def catalog() -> dict[str, Any]:
    """Subjects, chapters and grade levels for the home page's three boxes."""
    return get_catalog().model_dump()


# ---- practice -----------------------------------------------------------------------------
@router.get("/practice/sets")
def practice_sets() -> dict[str, Any]:
    return {"sets": practice.set_list(current_pack().concept)}


@router.get("/practice/items")
def practice_items(group: str = "squares", ids: str = "", think: str = "") -> dict[str, Any]:
    if ids:  # a plan saved on the device: the same questions, in the same order
        found = [current_pack().concept.item(i) for i in ids.split(",")[:20] if i]
        if not found or any(x is None or x.role not in ("practice", "prerequisite") for x in found):
            raise HTTPException(404, "unknown questions")
        asks = set(think.split(","))
        return {"items": [practice.public_item(x, x.id in asks) for x in found if x is not None]}
    items = [i for i in current_pack().concept.items if practice.is_regular(i) and i.group == group]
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


class FlagRequest(BaseModel):
    item_id: str


@router.post("/practice/flag")
def practice_flag(request: FlagRequest) -> dict[str, Any]:
    """ "Something's wrong with this question." Works on every question; a mistaken flag on a
    valid question costs nothing."""
    return practice.flag(_item(request.item_id))


@router.post("/practice/reveal")
def practice_reveal(request: FlagRequest) -> dict[str, Any]:
    """The hidden catch, for a flawed question the learner has already met (page reload)."""
    found = practice.reveal(_item(request.item_id))
    if found is None:
        raise HTTPException(404, "nothing to reveal")
    return found


@router.post("/practice/remember")
def practice_remember(request: FlagRequest) -> dict[str, Any]:
    """The "remember this answer" card for a question whose answer comes back later."""
    body = practice.remember(current_pack().concept, request.item_id)
    if body is None:
        raise HTTPException(404, "nothing to remember here")
    return body


@router.post("/practice/remind")
def practice_remind(request: FlagRequest) -> dict[str, Any]:
    """A reminder of a remembered value, at the small cost of a "hint used" mark."""
    body = practice.remind(current_pack().concept, request.item_id)
    if body is None:
        raise HTTPException(404, "no remembered value for this question")
    return body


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


class LearnerIn(BaseModel):
    """How the learner is doing in this lesson, so the tutor can adjust its depth."""

    state: Literal["new", "exploring", "developing", "proficient", "retained"]
    repeated: Annotated[list[Annotated[str, Field(max_length=120)]], Field(max_length=3)] = []
    hint_rate: Annotated[float, Field(ge=0, le=10)] = 0
    plans_wrong: Annotated[int, Field(ge=0, le=20)] = 0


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
    learner: LearnerIn | None = None
    seen_item_ids: Annotated[list[str], Field(max_length=300)] = []  # questions already met
    seen_example_ids: Annotated[list[str], Field(max_length=60)] = []  # examples already shown


@lru_cache
def _adapter(provider: str, key_present: bool, model: str) -> TutorPort:
    return build_adapter(get_settings())


def get_adapter(settings: Annotated[Settings, Depends(get_settings)]) -> TutorPort:
    return _adapter(*settings.tutor_identity)


def _learner_note(learner: LearnerIn | None) -> str:
    if learner is None:
        return ""
    parts = []
    if learner.repeated:
        parts.append("repeated mix-ups: " + "; ".join(learner.repeated))
    if learner.hint_rate >= 0.5:
        parts.append("uses hints often")
    if learner.plans_wrong >= 2:
        parts.append("their planned approach has often not worked")
    return ", ".join(parts)


def _remembered_values(concept: Concept, item: AssessmentItem | None) -> tuple[str, ...]:
    """What a reuse question needs the learner to recall: the tutor must not state it."""
    if item is None or item.variant != "reuse":
        return ()
    for bridge in concept.bridges:
        if bridge.reuse_item == item.id:
            store = concept.item(bridge.store_item)
            return tuple(store.protected_values()) if store else ()
    return ()


def _visual_kinds(concept: Concept) -> frozenset[str]:
    """The pictures the tutor may show, from what this chapter and level teaches."""
    shown = {lesson.interactive for lesson in concept.lessons}
    kinds: set[str] = set()
    if shown & {"square_grid", "root_tiles"}:
        kinds |= {"square_vs_double", "square_growth", "odd_layers", "root_tiles", "number_line"}
        kinds |= {"square_numbers", "peel_layers", "add_squares", "subtract_squares"}
    if "cube_lab" in shown:
        kinds.add("cube_layers")
    if shown & {"factor_tree", "pairing_board"}:
        kinds |= {"factor_tree", "prime_pairs"}
    if shown & {"exponent_lab", "powers_lab"}:
        kinds |= {"powers_multiply", "powers_divide", "powers_nested", "power_meaning"}
    if "exponent_lab" in shown:
        kinds.add("power_ladder")
    return frozenset(kinds)


def _tutor_context(request: TutorRequest) -> TutorContext:
    concept = current_pack().concept
    item = concept.item(request.item_id) if request.item_id else None
    lesson = concept.lesson(request.lesson_id or (item.group if item else ""))
    return TutorContext(
        topic=lesson.title if lesson else concept.title,
        lesson_id=lesson.id if lesson else "",
        hidden_values=_remembered_values(concept, item),
        visual_kinds=_visual_kinds(concept),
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
        learner_state=request.learner.state if request.learner else "",
        learner_note=_learner_note(request.learner),
    )


@router.post("/tutor")
def tutor(
    request: TutorRequest, adapter: Annotated[TutorPort, Depends(get_adapter)]
) -> dict[str, Any]:
    # Personal details are masked first, so nothing below ever sees them.
    message, masked = mask_pii(request.message)
    history = [t.model_copy(update={"text": mask_pii(t.text)[0]}) for t in request.history]
    request = request.model_copy(update={"message": message, "history": history})
    concept = current_pack().concept
    item = concept.item(request.item_id) if request.item_id else None
    lesson_id = request.lesson_id or (item.group if item else None)
    served = _serve_action(request, concept, item, lesson_id, adapter)
    if served is not None:
        return {**served, "masked": masked}
    outcome = answer_question(
        request.message, _tutor_context(request), adapter, concept.notes, lesson_id
    )
    return {
        "reply": outcome.reply,
        "mode": outcome.mode,
        "scope": outcome.scope,
        "refusal_kind": outcome.refusal_kind,
        "degraded": outcome.degraded,
        "visual": outcome.visual,
        "challenge": None,
        "example": None,
        "masked": masked,
    }


def _serve_action(
    request: TutorRequest,
    concept: Concept,
    item: AssessmentItem | None,
    lesson_id: str | None,
    adapter: TutorPort,
) -> dict[str, Any] | None:
    """ "Show me a worked example" and "give me a harder question": served from checked content,
    for a message that is on topic."""
    action = actions.detect(request.message)
    if action is None or lesson_id is None or concept.lesson(lesson_id) is None:
        return None
    refused = {Verdict.OFF_TOPIC, Verdict.ROLE_CHANGE, Verdict.INAPPROPRIATE, Verdict.SELF_HARM,
               Verdict.TOO_LONG, Verdict.EMPTY}  # fmt: skip
    if classify(request.message) in refused:
        return None
    base: dict[str, Any] = {
        "mode": adapter.mode, "scope": "in_scope", "refusal_kind": None, "degraded": False,
        "visual": None, "challenge": None, "example": None,
    }  # fmt: skip
    if action == "harder":
        return {
            **base,
            **actions.harder_question(concept, lesson_id, item, set(request.seen_item_ids)),
        }
    open_question = item is not None and request.item_state == "open"
    protected = (item.protected_values() if open_question and item else set()) | set(
        _remembered_values(concept, item)
    )
    return {
        **base,
        **actions.worked_example(concept, lesson_id, protected, set(request.seen_example_ids)),
    }


@router.get("/tutor/topic")
def tutor_topic(lesson_id: str | None = None) -> dict[str, str]:
    """What the tutor helps with on this screen, so the panel header can say so."""
    concept = current_pack().concept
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
        return {**chosen, "source": "authored", "degraded": False, "masked": False}
    if not request.text or not request.text.strip():
        raise HTTPException(422, "send an approach_id or some text")
    text, masked = mask_pii(request.text)
    if item.flaw is not None:
        # A flawed question is never sent to the AI tutor before the reveal: the answer could
        # give the catch away. A typed thought is matched against the authored patterns.
        if practice.notices_flaw(item, text):
            return {
                "verdict": "sound", "source": "authored", "degraded": False, "best_method": "",
                "response": "Sharp eye. You noticed something worth checking. Let's look at it.",
                "spotted": True, "reveal": practice.reveal(item), "masked": masked,
            }  # fmt: skip
        return {
            "verdict": "unclear", "source": "none", "degraded": False, "best_method": "",
            "response": practice.NEUTRAL_TYPED, "masked": masked,
        }  # fmt: skip
    context = _tutor_context(TutorRequest(message=text, screen="practice", item_id=item.id))
    outcome = evaluate_typed_approach(text, context, adapter)
    best = item.thinking.best_method if item.thinking else ""
    return {
        "verdict": outcome.verdict,
        "response": outcome.response,
        "best_method": best if outcome.evaluated else "",
        "source": "ai" if outcome.evaluated else "none",
        "degraded": outcome.degraded,
        "masked": masked,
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
    source: Literal["practice", "lesson", "flawed", "spot", "assessment"] = "practice"
    group: Annotated[str, Field(max_length=40)] = ""
    response: Annotated[str, Field(max_length=40)] = ""
    approach: Annotated[str, Field(max_length=20)] = ""
    time_ms: Annotated[int, Field(ge=0, le=3_600_000)] = 0


class StartingPoint(BaseModel):
    """What the starting-point check found: only ids, which the server turns into words."""

    start_lesson: Annotated[str, Field(max_length=40)]
    skills: Annotated[
        dict[Annotated[str, Field(max_length=40)], Annotated[str, Field(max_length=20)]],
        Field(max_length=10),
    ] = {}


class ReportRequest(BaseModel):
    attempts: Annotated[list[ReportAttempt], Field(max_length=2000)]
    starting_point: StartingPoint | None = None


def _attempts(records: list[ReportAttempt]) -> list[Attempt]:
    return [
        Attempt(
            a.session_id, a.item_id, a.correct, a.attempt_no, a.hints_used,
            tuple(a.misconception_tags), a.ts, a.source, a.group, a.time_ms, a.approach,
        )
        for a in records
    ]  # fmt: skip


@router.post("/report")
def report(request: ReportRequest) -> dict[str, Any]:
    attempts = _attempts(request.attempts)
    concept = current_pack().concept
    order = [(lesson.id, lesson.title) for lesson in concept.lessons]
    points = build_curve(attempts, dict(order), {i.id: i for i in concept.items})
    labels = {m.id: m.summary for m in concept.misconceptions}
    started = (
        placement.report_line(
            concept, request.starting_point.start_lesson, request.starting_point.skills
        )
        if request.starting_point
        else None
    )
    return {
        "points": points,
        "report": {**build_report(attempts, points, labels, order), "started": started},
        "catches": catches_summary(attempts),
        "insights": build_insights(attempts, concept),
    }


# ---- mastery, recommendations and adaptive practice ---------------------------------------
class MasteryRequest(BaseModel):
    attempts: Annotated[list[ReportAttempt], Field(max_length=2000)] = []
    started: Annotated[list[str], Field(max_length=20)] = []  # lessons the learner has opened
    completed: Annotated[list[str], Field(max_length=20)] = []  # lessons finished


def _href(rec: Recommendation) -> str:
    if rec.kind in ("lesson", "review", "next_lesson"):
        return f"/lesson/{rec.lesson_id}"
    if rec.kind in ("practice", "harder"):
        return f"/practice?set={rec.lesson_id}"
    return "/learn"


def _rec_body(rec: Recommendation) -> dict[str, str]:
    return {
        "kind": rec.kind, "lesson_id": rec.lesson_id, "title": rec.title,
        "reason": rec.reason, "action": rec.action, "href": _href(rec),
    }  # fmt: skip


def _mastery_body(m: LessonMastery, names: dict[str, str]) -> dict[str, Any]:
    return {
        "lesson_id": m.lesson_id,
        "state": m.state,
        "score": m.score,
        "questions": m.questions,
        "sessions": m.sessions,
        "hint_rate": m.hint_rate,
        "repeated": [names.get(t, t) for t in m.repeated_tags],
        "reasons": list(m.reasons),
    }


def _all_mastery(request: MasteryRequest) -> dict[str, LessonMastery]:
    concept = current_pack().concept
    items = {i.id: i for i in concept.items}
    attempts = _attempts(request.attempts)
    started = set(request.started) | set(request.completed)
    return {
        lesson.id: lesson_mastery(lesson.id, attempts, items, lesson.id in started)
        for lesson in concept.lessons
    }


@router.post("/mastery")
def mastery(request: MasteryRequest) -> dict[str, Any]:
    concept = current_pack().concept
    states = _all_mastery(request)
    mixups = {m.id: m.summary for m in concept.misconceptions}
    names = {m.id: m.summary.rstrip(".") for m in concept.misconceptions}
    completed = set(request.completed)
    lessons = []
    for index, lesson in enumerate(concept.lessons):
        following = concept.lessons[index + 1] if index + 1 < len(concept.lessons) else None
        rec = recommend_for(lesson, states[lesson.id], mixups, following, lesson.id in completed)
        lessons.append(
            {
                **_mastery_body(states[lesson.id], names),
                "title": lesson.title,
                "recommendation": _rec_body(rec),
            }
        )
    return {
        "lessons": lessons,
        "next": _rec_body(next_step(concept.lessons, states, mixups, completed)),
    }


class PlanRequest(MasteryRequest):
    group: Annotated[str, Field(max_length=40)]


@router.post("/practice/plan")
def practice_plan(request: PlanRequest) -> dict[str, Any]:
    """The questions for a practice session, chosen from how this lesson is going."""
    concept = current_pack().concept
    if concept.lesson(request.group) is None:
        raise HTTPException(404, "unknown set")
    states = _all_mastery(request)
    plan = plan_practice(
        concept.items,
        states[request.group],
        _attempts(request.attempts),
        request.group,
        concept.bridges,
    )
    by_id = {i.id: i for i in concept.items}
    return {
        "items": [practice.public_item(by_id[i], i in plan.think) for i in plan.item_ids],
        "think": list(plan.think),
        "reason": plan.reason,
        "strategy": plan.strategy,
        "state": states[request.group].state,
        "bridges": [
            {
                "id": b.id,
                "store_item": b.store_item,
                "reuse_item": b.reuse_item,
                "label": b.label,
                "gap": b.gap,
            }
            for b in plan.bridges
        ],
    }
