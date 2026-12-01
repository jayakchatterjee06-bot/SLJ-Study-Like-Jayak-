"""FastAPI entry point. Run with: uvicorn app.main:app --reload --port 8001"""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api import router as api_router
from app.config import get_settings
from app.features.curriculum.loader import get_square_numbers

WEB_DIR = Path(__file__).parent / "web"

app = FastAPI(title="SLJ (Study Like Jayak)")
app.include_router(api_router)
app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
templates = Jinja2Templates(directory=WEB_DIR / "templates")


def _page(
    request: Request, template: str, nav: str, extra: dict[str, object] | None = None
) -> HTMLResponse:
    pack = get_square_numbers()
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


@app.get("/learn", response_class=HTMLResponse)
def learn(request: Request) -> HTMLResponse:
    return _page(request, "learn.html", "learn")


@app.get("/lesson")
def lesson_redirect() -> RedirectResponse:
    return RedirectResponse("/learn")


@app.get("/lesson/{lesson_id}", response_class=HTMLResponse)
def lesson(request: Request, lesson_id: str) -> HTMLResponse:
    if get_square_numbers().concept.lesson(lesson_id) is None:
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
        "gemini_key_configured": settings.gemini_key_configured,
    }
