import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
STATIC = Path(__file__).resolve().parents[1] / "app" / "web" / "static"
PAGES = ["/", "/lesson", "/practice", "/progress", "/components"]


def test_health_reports_ok_without_leaking_key() -> None:
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert "gemini_api_key" not in body


@pytest.mark.parametrize("path", PAGES)
def test_pages_render_with_shell_landmarks(path: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    html = response.text
    assert '<main id="main"' in html
    assert "Skip to content" in html
    assert 'id="present-toggle"' in html
    assert '<html lang="en"' in html


def test_nav_marks_the_current_page() -> None:
    assert 'href="/lesson" aria-current="page"' in client.get("/lesson").text


def test_no_raw_colours_outside_the_token_file() -> None:
    colour = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")
    offenders: list[str] = []
    for path in list(STATIC.rglob("*.css")) + list(STATIC.rglob("*.js")):
        if path.name == "tokens.css":
            continue
        if colour.search(path.read_text(encoding="utf-8")):
            offenders.append(path.name)
    templates = (Path(__file__).resolve().parents[1] / "app" / "web" / "templates").glob("*.html")
    offenders += [t.name for t in templates if colour.search(t.read_text(encoding="utf-8"))]
    assert offenders == []


def test_touch_target_and_reduced_motion_rules_exist_in_the_styles() -> None:
    css = (STATIC / "css" / "app.css").read_text(encoding="utf-8")
    tokens = (STATIC / "css" / "tokens.css").read_text(encoding="utf-8")
    assert "--touch-target: 44px" in tokens
    assert "prefers-reduced-motion: reduce" in tokens
    assert "min-height: var(--touch-target)" in css
