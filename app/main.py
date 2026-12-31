"""FastAPI entry point. Run with: uvicorn app.main:app --reload --port 8001"""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api import router as api_router
from app.api_identity import router as identity_router
from app.config import get_settings
from app.features.curriculum.selection import current_pack, select_from_cookie

WEB_DIR = Path(__file__).parent / "web"


async def _select_pack(slj_choice: Annotated[str | None, Cookie()] = None) -> None:
    """Remember, for this request, which chapter and level the learner picked on the home page."""
    select_from_cookie(slj_choice)


app = FastAPI(title="SLJ (Study Like Jayak)", dependencies=[Depends(_select_pack)])
app.include_router(api_router)
app.include_router(identity_router)


@app.middleware("http")
async def _revalidate_static(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Scripts and styles are checked with the server on every load (cheap: an unchanged file
    answers 304), so an updated picture or page script never stays stale in the browser."""
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
templates = Jinja2Templates(directory=WEB_DIR / "templates")


def _page(
    request: Request, template: str, nav: str, extra: dict[str, object] | None = None
) -> HTMLResponse:
    pack = current_pack()
    context = {
        "nav": nav,
        "pack": pack,
        "concept": pack.concept,
        "practice_count": sum(1 for i in pack.concept.items if i.role == "practice"),
        **(extra or {}),
    }
    return templates.TemplateResponse(request, template, context)


@app.get("/", response_class=HTMLResponse)
def home(request: Request) -> HTMLResponse:
    return _page(request, "home.html", "home")


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request) -> HTMLResponse:
    return _page(request, "login.html", "")


@app.get("/welcome", response_class=HTMLResponse)
def welcome_page(request: Request) -> HTMLResponse:
    return _page(request, "welcome.html", "")


@app.get("/check", response_class=HTMLResponse)
def check_page(request: Request) -> HTMLResponse:
    return _page(request, "check.html", "")


@app.get("/check/result", response_class=HTMLResponse)
def check_result_page(request: Request) -> HTMLResponse:
    return _page(request, "check_result.html", "")


@app.get("/learn", response_class=HTMLResponse)
def learn(request: Request) -> HTMLResponse:
    return _page(request, "learn.html", "learn")


@app.get("/lesson")
def lesson_redirect() -> RedirectResponse:
    return RedirectResponse("/learn")


@app.get("/lesson/{lesson_id}", response_class=HTMLResponse)
def lesson(request: Request, lesson_id: str) -> HTMLResponse:
    if current_pack().concept.lesson(lesson_id) is None:
        raise HTTPException(404, "unknown lesson")
    return _page(request, "lesson.html", "learn", {"lesson_id": lesson_id})


@app.get("/practice", response_class=HTMLResponse)
def practice(request: Request) -> HTMLResponse:
    return _page(request, "practice.html", "practice")


@app.get("/progress", response_class=HTMLResponse)
def progress(request: Request) -> HTMLResponse:
    return _page(request, "progress.html", "progress")


@app.get("/components", response_class=HTMLResponse)
def components(request: Request) -> HTMLResponse:
    return _page(request, "components.html", "")


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> RedirectResponse:
    return RedirectResponse("/static/img/favicon.svg")


@app.get("/health")
def health() -> dict[str, object]:
    settings = get_settings()
    return {
        "status": "ok",
        "env": settings.app_env,
        "tutor_provider": settings.tutor_provider,
        # Reports only whether a key exists, never the key itself.
        "claude_key_configured": settings.claude_key_configured,
        "openai_key_configured": settings.openai_key_configured,
        "groq_key_configured": settings.groq_key_configured,
    }
