import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
STATIC = Path(__file__).resolve().parents[1] / "app" / "web" / "static"
PAGES = [
    "/",
    "/login",
    "/welcome",
    "/check",
    "/check/result",
    "/learn",
    "/lesson/squares",
    "/lesson/prime-factors",
    "/practice",
    "/progress",
    "/components",
]


def test_health_reports_ok_without_leaking_key() -> None:
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert "anthropic_api_key" not in body
    assert not any("gemini" in key for key in body)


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
    assert 'href="/learn" aria-current="page"' in client.get("/learn").text
    assert 'href="/learn" aria-current="page"' in client.get("/lesson/squares").text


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


def _token(name: str) -> str:
    tokens = (STATIC / "css" / "tokens.css").read_text(encoding="utf-8")
    match = re.search(rf"--{name}:\s*(#[0-9A-Fa-f]{{6}})", tokens)
    assert match, name
    return match.group(1)


def _luminance(hex_colour: str) -> float:
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(foreground: str, background: str) -> float:
    lighter, darker = sorted((_luminance(foreground), _luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


@pytest.mark.parametrize(
    "text, background",
    [
        ("text", "bg"), ("text", "surface"), ("text-muted", "bg"), ("text-muted", "surface"),
        ("text-muted", "surface-muted"), ("text-muted", "info-soft"),
        ("correct-text", "correct-soft"), ("retry-text", "retry-soft"),
        ("info-text", "info-soft"), ("primary", "surface"), ("primary", "primary-soft"),
        ("on-primary", "primary"), ("text", "correct-soft"), ("text", "retry-soft"),
        ("text", "info-soft"), ("text", "primary-soft"), ("text", "tutor-soft"),
        ("text-muted", "tutor-soft"),
    ],
)  # fmt: skip
def test_text_pairings_meet_wcag_aa(text: str, background: str) -> None:
    assert _contrast(_token(text), _token(background)) >= 4.5


@pytest.mark.parametrize("path", PAGES)
def test_pages_use_root_relative_urls_behind_a_proxy(path: str) -> None:
    """A tunnel or proxy may rewrite the Host header (for example to localhost), so pages
    must never build absolute app or static URLs from it; otherwise styles fail to load."""
    response = client.get(path, headers={"Host": "example.test"})
    assert response.status_code == 200
    html = response.text
    assert "example.test" not in html
    assert not re.search(r"""(?:href|src|action)\s*=\s*["']https?://""", html)
    assert 'href="/static/css/tokens.css"' in html
    assert 'href="/static/css/app.css"' in html


@pytest.mark.parametrize(
    ("path", "target"), [("/lesson", "/learn"), ("/favicon.ico", "/static/img/favicon.svg")]
)
def test_redirects_are_root_relative(path: str, target: str) -> None:
    response = client.get(path, headers={"Host": "example.test"}, follow_redirects=False)
    assert response.headers["location"] == target


def test_scripts_are_revalidated_so_an_update_is_never_stale() -> None:
    from fastapi.testclient import TestClient

    from app.main import app

    reply = TestClient(app).get("/static/js/tutor-visual.js")
    assert reply.status_code == 200 and reply.headers["cache-control"] == "no-cache"
