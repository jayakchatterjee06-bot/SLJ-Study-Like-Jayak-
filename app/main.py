"""FastAPI entry point. Run with: uvicorn app.main:app --reload"""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import get_settings

WEB_DIR = Path(__file__).parent / "web"

app = FastAPI(title="SLJ (Study Like Jayak)")
app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
templates = Jinja2Templates(directory=WEB_DIR / "templates")


@app.get("/", response_class=HTMLResponse)
def hello(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "hello.html", {"settings": get_settings()})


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
