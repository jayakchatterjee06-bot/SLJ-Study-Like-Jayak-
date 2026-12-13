"""End-to-end tests of the demo login, the chat, the starting-point check and "My problems" in a
real browser (installed Google Chrome), on a laptop and an iPad-sized touch screen.

Run with: pytest tests/e2e -m e2e   (skipped automatically if Chrome is not installed)
"""

import json
import os
import re
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from playwright.sync_api import Browser, BrowserContext, Page, expect, sync_playwright

pytestmark = pytest.mark.e2e
ROOT = Path(__file__).resolve().parents[2]
CHROME = Path("/Applications/Google Chrome.app")
CONTENT = json.loads((ROOT / "content/cbse/class7/squares-cubes-exponents.json").read_text())
ANSWERS = {
    i["prompt"]: i
    for i in CONTENT["concept"]["items"]
    if i["role"] == "prerequisite" or i.get("placement")
}
LAPTOP = {"viewport": {"width": 1280, "height": 900}}
IPAD = {"viewport": {"width": 820, "height": 1180}, "has_touch": True, "is_mobile": False}


class Site:
    def __init__(self, url: str, db_path: Path) -> None:
        self.url, self.db_path = url, db_path


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Site]:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    db_path = tmp_path_factory.mktemp("demo-db") / "demo.sqlite3"
    env = {**os.environ, "TUTOR_PROVIDER": "mock", "APP_ENV": "test", "SLJ_DB_PATH": str(db_path)}
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )  # fmt: skip
    url = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            if httpx.get(f"{url}/health").status_code == 200:
                break
        except httpx.TransportError:
            time.sleep(0.1)
    yield Site(url, db_path)
    server.terminate()
    server.wait(timeout=5)


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    if not CHROME.exists():
        pytest.skip("Google Chrome is not installed")
    with sync_playwright() as pw:
        instance = pw.chromium.launch(channel="chrome")
        yield instance
        instance.close()


def new_page(browser: Browser, **options: Any) -> tuple[BrowserContext, Page]:
    context = browser.new_context(**options)
    page = context.new_page()
    page.on("pageerror", lambda error: pytest.fail(f"page error: {error}"))
    return context, page


def click(page: Page, selector_or_locator: Any, touch: bool) -> None:
    target = (
        page.locator(selector_or_locator)
        if isinstance(selector_or_locator, str)
        else selector_or_locator
    )
    target.tap() if touch else target.click()


def sign_up(page: Page, site: Site, name: str, pin: str, touch: bool = False) -> None:
    page.goto(f"{site.url}/login")
    click(page, page.get_by_role("button", name="Create a demo account").first, touch)
    page.fill("#nickname", name)
    page.fill("#pin", pin)
    click(page, page.get_by_role("button", name="Create demo account"), touch)
    page.wait_for_url("**/welcome")


def run_chat(page: Page, touch: bool, grade: str = "Class 7") -> None:
    def tap(label: str) -> None:
        button = page.get_by_role("button", name=label, exact=True)
        button.wait_for()
        click(page, button, touch)

    for label in ["Yes", grade, "Practise", "Sounds good", "I know a little", "20 minutes"]:
        tap(label)
    tap("Start the check")
    page.wait_for_url("**/check")


def answer_check(page: Page, touch: bool, wrong: tuple[str, ...] = ("7 × 8", "9 × 6")) -> None:
    """Answers every question (right, except the named prompts) by reading the content file."""
    page.wait_for_selector("#check-progress")
    total = int(page.inner_text("#check-progress").split()[-1])
    assert total == 9
    for _ in range(total):
        page.wait_for_selector(".item-prompt")
        prompt = page.inner_text(".item-prompt")
        item = ANSWERS[prompt]
        if page.locator("input[type=radio]").count():
            page.locator(f"input[type=radio][value={item['correct_option']}]").check()
        else:
            page.fill("#answer", "1" if any(w in prompt for w in wrong) else str(item["answer"]))
        button = page.get_by_role(
            "button", name="Finish" if page.get_by_role("button", name="Finish").count() else "Next"
        )
        click(page, button, touch)
    page.wait_for_url("**/check/result")


def sign_up_and_check(page: Page, site: Site, name: str, touch: bool = False) -> None:
    sign_up(page, site, name, "1234", touch)
    run_chat(page, touch)
    answer_check(page, touch)


# ---- 1. the whole way in: sign up, chat, check, result, my problems, progress ---------------
@pytest.mark.parametrize("device", [LAPTOP, IPAD], ids=["laptop", "ipad-touch"])
def test_sign_up_chat_check_result_problems_and_progress(
    browser: Browser, site: Site, device: dict[str, Any]
) -> None:
    touch = bool(device.get("has_touch"))
    context, page = new_page(browser, **device)
    name = "Riya Laptop" if not touch else "Riya Ipad"
    sign_up_and_check(page, site, name, touch)
    expect(page.get_by_role("heading", name="Here's your starting point")).to_be_visible()
    # two times-table answers were wrong on purpose: a warm-up comes first, never a score
    expect(page.locator("#result-root")).to_contain_text("warm-up on times tables")
    expect(page.locator("#result-root")).not_to_contain_text("%")
    expect(page.get_by_text("Not yet")).to_be_visible()
    click(page, "#start-problems", touch)
    page.wait_for_selector("#progress-label")
    assert "my problems" in page.inner_text("#progress-label").lower()
    first = page.locator(".item-prompt").first.inner_text()
    assert "×" in first  # the warm-up problems come first
    page.fill("input[id^=answer-]", "1")  # a wrong answer: the usual practice feedback appears
    click(page, page.get_by_role("button", name="Check my answer"), touch)
    expect(page.locator(".item-feedback")).not_to_be_empty()
    page.goto(f"{site.url}/progress")
    expect(page.get_by_role("heading", name="Starting point")).to_be_visible()
    expect(page.get_by_text("Started from")).to_be_visible()
    expect(page.get_by_role("link", name="Check my starting point again")).to_be_visible()
    expect(page.locator("#account-slot")).to_contain_text(name)
    context.close()


# ---- 2. the same, with the keyboard only ----------------------------------------------------
def test_the_whole_flow_works_by_keyboard_only(browser: Browser, site: Site) -> None:
    context, page = new_page(browser, **LAPTOP)
    page.goto(f"{site.url}/login")
    page.keyboard.press("Shift+Tab")  # from the nickname box back to the "Create" tab
    page.keyboard.press("Space")
    page.keyboard.type("Keys Only")
    page.keyboard.press("Tab")
    page.keyboard.type("4321")
    page.keyboard.press("Enter")
    page.wait_for_url("**/welcome")
    for _ in range(
        7
    ):  # name, class, goal, chapter, feeling, time, start: the first button each time
        page.wait_for_function("!!document.activeElement?.closest('.chat__choices')")
        page.keyboard.press("Enter")
    page.wait_for_url("**/check")
    page.wait_for_selector("#check-progress")
    for _ in range(9):
        page.wait_for_selector(".item-prompt")
        item = ANSWERS[page.inner_text(".item-prompt")]
        if page.locator("input[type=radio]").count():
            ids = [o["id"] for o in item["options"]]
            page.locator("input[type=radio]").first.focus()
            for _ in range(ids.index(item["correct_option"])):
                page.keyboard.press("ArrowDown")
        else:
            page.keyboard.type(str(item["answer"]))
        page.keyboard.press("Enter")
    page.wait_for_url("**/check/result")
    page.wait_for_function(
        "document.activeElement?.id === 'start-problems' || document.activeElement?.id === 'go-lesson'"
    )
    page.keyboard.press("Enter")
    page.wait_for_url(re.compile(r".*/(practice\?set=my-start|lesson/.+)"))
    context.close()


# ---- 3. the server's database is wiped: the same browser restores the account ---------------
def test_wiped_database_is_restored_from_the_browser_backup(browser: Browser, site: Site) -> None:
    context, page = new_page(browser, **LAPTOP)
    sign_up_and_check(page, site, "Wipe Test")
    attempts_before = page.evaluate(
        "Object.entries(localStorage).filter(([k]) => k.includes('progress')).map(([, v]) => JSON.parse(v).attempts.length)"
    )
    assert attempts_before and attempts_before[0] >= 9
    site.db_path.unlink()  # a host that wipes its disk on restart
    page.goto(f"{site.url}/progress")
    page.wait_for_url("**/login**")  # the sign-in is gone: back to login with the name filled in
    assert page.input_value("#nickname") == "Wipe Test"
    page.fill("#pin", "1234")
    page.get_by_role("button", name="Log in").last.click()
    page.wait_for_url(re.compile(r".*/(welcome|)$"))
    me = page.evaluate("fetch('/api/me').then(r => r.json())")
    assert me["user"]["nickname"] == "Wipe Test" and me["last_assessment"]["start"]["lesson_id"]
    page.goto(f"{site.url}/progress")
    expect(page.get_by_role("heading", name="Starting point")).to_be_visible()
    attempts_after = page.evaluate(
        "Object.entries(localStorage).filter(([k]) => k.includes('progress')).map(([, v]) => JSON.parse(v).attempts.length)"
    )
    assert attempts_after == attempts_before  # the answers are still here
    # and a wrong PIN against the backup is refused
    page.evaluate("fetch('/api/auth/logout', {method: 'POST'})")
    site.db_path.unlink(missing_ok=True)
    page.goto(f"{site.url}/login?nickname=Wipe+Test")
    page.fill("#pin", "0000")
    page.get_by_role("button", name="Log in").last.click()
    expect(page.locator("#auth-status")).to_contain_text("PIN isn't right")
    context.close()


# ---- 4. a second browser: the profile and the progress follow the account -------------------
def test_a_second_browser_gets_the_profile_and_progress(browser: Browser, site: Site) -> None:
    first_context, first = new_page(browser, **LAPTOP)
    sign_up_and_check(first, site, "Two Devices")
    for _ in range(40):  # the progress is sent a couple of seconds after the last answer
        sent = first.evaluate(
            "fetch('/api/me/progress/squares-cubes-exponents/7').then(r => r.json())"
        )
        if sent["data"] and sent["data"].get("startingPoint"):
            break
        first.wait_for_timeout(500)
    else:
        pytest.fail("the progress never reached the server")
    second_context, second = new_page(browser, **LAPTOP)
    second.goto(f"{site.url}/login")
    second.fill("#nickname", "Two Devices")
    second.fill("#pin", "1234")
    second.get_by_role("button", name="Log in").last.click()
    second.wait_for_url(re.compile(r".*/(welcome|)$"))
    me = second.evaluate("fetch('/api/me').then(r => r.json())")
    assert me["profile"]["grade"] == "7" and me["last_plan"]["goal"] == "practise"
    second.goto(f"{site.url}/progress")
    expect(second.get_by_role("heading", name="Starting point")).to_be_visible()
    assert second.evaluate("JSON.parse(localStorage.getItem('slj.choice')).grade") == "7"
    first_context.close()
    second_context.close()


# ---- 5. two accounts on one device keep their own progress ----------------------------------
def test_two_accounts_on_one_device_keep_separate_progress(browser: Browser, site: Site) -> None:
    context, page = new_page(browser, **LAPTOP)
    sign_up_and_check(page, site, "First Learner")
    page.goto(f"{site.url}/progress")
    expect(page.get_by_role("heading", name="Starting point")).to_be_visible()
    page.get_by_role("button", name="Sign out").click()
    page.wait_for_url("**/login")
    sign_up(page, site, "Second Learner", "5678")
    page.goto(f"{site.url}/progress")
    expect(page.get_by_role("heading", name="Starting point")).to_have_count(
        0
    )  # nothing carried over
    context.close()


# ---- 6. the guest path behaves as the app always did ----------------------------------------
def test_guest_path_keeps_old_progress_and_skips_login(browser: Browser, site: Site) -> None:
    context, page = new_page(browser, **LAPTOP)
    attempts = [
        {"session_id": "old", "item_id": f"sq-p{n}", "correct": n % 2 == 0, "attempt_no": 1,
         "hints_used": 0, "misconception_tags": [], "ts": f"2026-12-01T10:0{n}:00Z",
         "source": "practice", "group": "squares"}
        for n in range(1, 6)
    ]  # fmt: skip
    old = json.dumps(
        {"version": 3, "attempts": attempts, "lessons": {}, "practice": {"sets": {}}, "items": {}}
    )
    context.add_init_script(
        f"if (!localStorage.getItem('slj.progress.v1')) localStorage.setItem('slj.progress.v1', {json.dumps(old)})"
    )
    page.goto(f"{site.url}/progress")
    page.wait_for_url("**/login")  # neither signed in nor a guest yet
    page.get_by_role("button", name="Continue without an account").click()
    page.wait_for_url(f"{site.url}/")
    expect(page.locator("#account-slot")).to_contain_text("Log in")
    page.goto(f"{site.url}/progress")
    expect(page.locator(".chart-frame")).to_be_visible()  # the old session is still on the curve
    page.goto(f"{site.url}/learn")
    expect(page).to_have_url(f"{site.url}/learn")
    context.close()


# ---- 7. states: an unreachable server and a signed-out visitor -------------------------------
def test_login_shows_calm_messages_for_a_wrong_pin_and_an_unknown_name(
    browser: Browser, site: Site
) -> None:
    context, page = new_page(browser, **LAPTOP)
    sign_up(page, site, "Calm Check", "1234")
    page.evaluate("fetch('/api/auth/logout', {method: 'POST'})")
    page.goto(f"{site.url}/login")
    page.fill("#nickname", "Calm Check")
    page.fill("#pin", "9999")
    page.get_by_role("button", name="Log in").last.click()
    expect(page.locator("#auth-status")).to_contain_text("Check the 4 digits")
    page.fill("#nickname", "Nobody Here")
    page.fill("#pin", "1234")
    page.get_by_role("button", name="Log in").last.click()
    expect(page.locator("#auth-status")).to_contain_text("couldn't find that nickname")
    page.get_by_role("button", name="Create a demo account").last.click()
    expect(page.get_by_role("button", name="Create demo account")).to_be_visible()
    context.close()


def test_the_login_page_says_it_is_a_demo(browser: Browser, site: Site) -> None:
    context, page = new_page(browser, **LAPTOP)
    page.goto(f"{site.url}/login")
    expect(page.get_by_text("Demo login. Use a made-up name")).to_be_visible()
    context.close()


def test_home_says_where_progress_is_saved(browser: Browser, site: Site) -> None:
    context, page = new_page(browser, **LAPTOP)
    page.goto(f"{site.url}/login")
    page.get_by_role("button", name="Continue without an account").click()
    page.wait_for_url(f"{site.url}/")
    expect(page.get_by_text("Your progress stays on this device.")).to_be_visible()
    context.close()
    context, page = new_page(browser, **LAPTOP)
    sign_up(page, site, "Where Saved", "1234")
    page.goto(f"{site.url}/")
    expect(page.get_by_text("saved to your demo account")).to_be_visible()
    expect(page.get_by_text("Your progress stays on this device.")).to_have_count(0)
    context.close()


def test_present_view_enlarges_the_chat_text(browser: Browser, site: Site) -> None:
    context, page = new_page(browser, **LAPTOP)
    sign_up(page, site, "Present Mode", "1234")
    page.wait_for_selector(".chat__msg")
    before = page.evaluate(
        "parseFloat(getComputedStyle(document.querySelector('.chat__msg')).fontSize)"
    )
    page.get_by_role("button", name="Present").click()
    after = page.evaluate(
        "parseFloat(getComputedStyle(document.querySelector('.chat__msg')).fontSize)"
    )
    assert after > before
    context.close()


def test_reduced_motion_shows_the_chat_without_pauses(browser: Browser, site: Site) -> None:
    context, page = new_page(browser, reduced_motion="reduce", **LAPTOP)
    sign_up(page, site, "Calm Motion", "1234")
    page.get_by_role("button", name="Yes", exact=True).wait_for(
        timeout=1500
    )  # no 450 ms pauses to wait for
    context.close()
