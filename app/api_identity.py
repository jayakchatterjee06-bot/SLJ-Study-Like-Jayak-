"""HTTP routes for the demo login, the profile, plans and the synced progress copy.

Logic lives in app/features/identity. Cookie `slj_session` holds a random token (stored hashed);
it is HttpOnly and SameSite=Lax, and Secure when the request came over HTTPS.
"""

from functools import lru_cache
from typing import Annotated, Any

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.config import get_settings
from app.features.curriculum.selection import current_choice, current_pack
from app.features.identity import chat, security
from app.features.identity.service import IdentityError, IdentityService, User
from app.features.mastery import placement
from app.features.practice import service as practice

router = APIRouter(prefix="/api")
COOKIE = "slj_session"


@lru_cache
def _service(db_path: str) -> IdentityService:
    return IdentityService(db_path)


def get_service() -> IdentityService:
    return _service(get_settings().slj_db_path)


Service = Annotated[IdentityService, Depends(get_service)]


def current_user(service: Service, slj_session: Annotated[str | None, Cookie()] = None) -> User:
    user = service.user_for_token(slj_session)
    if user is None:
        raise HTTPException(401, "not_signed_in")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def _fail(error: IdentityError) -> HTTPException:
    return HTTPException(error.status, error.code)


def _set_cookie(request: Request, response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE,
        token,
        max_age=security.SESSION_DAYS * 86400,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/",
    )


class Credentials(BaseModel):
    nickname: str = Field(max_length=60)
    pin: str = Field(max_length=8)


class RestoreRequest(Credentials):
    backup: dict[str, Any]


class ProfileBody(BaseModel):
    display_name: str = Field(max_length=60)
    grade: str = Field(max_length=2)
    chapter: str = Field(max_length=60)


class PlanBody(BaseModel):
    goal: str = Field(max_length=20)
    confidence: str = Field(max_length=20)
    minutes: int
    notes: str = Field(default="", max_length=200)


class ProgressBody(BaseModel):
    data: dict[str, Any]
    updated_at: str = Field(max_length=40)


@router.post("/auth/signup", status_code=201)
def signup(body: Credentials, request: Request, response: Response, service: Service) -> Any:
    try:
        user, backup, token = service.signup(body.nickname, body.pin)
    except IdentityError as error:
        raise _fail(error) from error
    _set_cookie(request, response, token)
    return {"user": user.public(), "backup": backup}


@router.post("/auth/login")
def login(body: Credentials, request: Request, response: Response, service: Service) -> Any:
    try:
        user, backup, token = service.login(body.nickname, body.pin)
    except IdentityError as error:
        raise _fail(error) from error
    _set_cookie(request, response, token)
    return {"user": user.public(), "backup": backup}


@router.post("/auth/restore", status_code=201)
def restore(body: RestoreRequest, request: Request, response: Response, service: Service) -> Any:
    try:
        user, backup, token = service.restore(body.nickname, body.pin, body.backup)
    except IdentityError as error:
        raise _fail(error) from error
    _set_cookie(request, response, token)
    return {"user": user.public(), "backup": backup}


@router.post("/auth/logout", status_code=204)
def logout(
    response: Response, service: Service, slj_session: Annotated[str | None, Cookie()] = None
) -> None:
    service.logout(slj_session)
    response.delete_cookie(COOKIE, path="/")


@router.get("/me")
def me(user: CurrentUser, service: Service) -> Any:
    return service.me(user)


@router.put("/me/profile")
def put_profile(body: ProfileBody, user: CurrentUser, service: Service) -> Any:
    try:
        service.set_profile(user, body.display_name, body.grade, body.chapter)
    except IdentityError as error:
        raise _fail(error) from error
    return {"ok": True}


@router.post("/me/plans", status_code=201)
def post_plan(body: PlanBody, user: CurrentUser, service: Service) -> Any:
    try:
        service.add_plan(user, body.goal, body.confidence, body.minutes, body.notes)
    except IdentityError as error:
        raise _fail(error) from error
    return {"ok": True}


@router.get("/me/progress/{chapter}/{grade}")
def get_progress(chapter: str, grade: str, user: CurrentUser, service: Service) -> Any:
    return service.get_progress(user, chapter, grade)


@router.put("/me/progress/{chapter}/{grade}")
def put_progress(
    chapter: str, grade: str, body: ProgressBody, user: CurrentUser, service: Service
) -> Any:
    try:
        return service.put_progress(user, chapter, grade, body.data, body.updated_at)
    except IdentityError as error:
        raise _fail(error) from error


@router.get("/chat/script")
def chat_script() -> Any:
    return chat.script()


# ---- the starting-point check ---------------------------------------------------------------
class CheckAnswerIn(BaseModel):
    item_id: str = Field(max_length=40)
    response: str = Field(default="", max_length=40)
    dont_know: bool = False
    time_ms: int = Field(default=0, ge=0, le=3_600_000)


class CheckSubmit(BaseModel):
    answers: list[CheckAnswerIn] = Field(max_length=20)
    # Questions the learner already met in practice, oldest first, so new ones come first.
    seen: list[str] = Field(default=[], max_length=300)


@router.get("/check")
def check_questions(user: CurrentUser) -> Any:
    """The check's questions in order. Answers are never included."""
    items = placement.check_items(current_pack().concept)
    return {
        "items": [practice.public_item(i) for i in items],
        "count": len(items),
        "minutes": placement.check_minutes(len(items)),
    }


@router.post("/check/submit")
def check_submit(body: CheckSubmit, user: CurrentUser, service: Service) -> Any:
    pack = current_pack()
    chapter_id, grade = current_choice()
    last = service.me(user)["last_plan"] or {}
    plan = placement.Plan(
        goal=last.get("goal", "learn"),
        confidence=last.get("confidence", "little"),
        minutes=int(last.get("minutes", 20)),
    )
    answers = [
        placement.Answer(a.item_id, a.response, a.dont_know, a.time_ms) for a in body.answers
    ]
    created = security.iso(security.now())
    try:
        result, graded = placement.build_result(pack, chapter_id, answers, plan, body.seen, created)
    except placement.CheckError as error:
        raise HTTPException(422, "answer_every_question") from error
    service.save_assessment(
        user,
        chapter_id,
        grade,
        [
            {"item_id": a.item_id, "dont_know": a.dont_know, "time_ms": a.time_ms}
            for a in body.answers
        ],
        result,
    )
    by_id = {i.id: i for i in pack.concept.items}
    return {
        "result": result,
        # What the browser records as the learner's own evidence (see repository.addAttempt).
        "graded": [
            {"item_id": item_id, "correct": ok, "misconception_tags": list(tags),
             "group": by_id[item_id].group}
            for item_id, (ok, tags) in graded.items()
        ],
    }  # fmt: skip
