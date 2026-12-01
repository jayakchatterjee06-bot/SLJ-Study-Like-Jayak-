"""End-to-end test of the whole learning loop in a real browser (installed Google Chrome).

Run with: pytest tests/e2e -m e2e   (skipped automatically if Chrome is not installed)
"""

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Page, Playwright, expect, sync_playwright

pytestmark = pytest.mark.e2e
ROOT = Path(__file__).resolve().parents[2]
CHROME = Path("/Applications/Google Chrome.app")

WRONG_FIRST = {0: "14", 2: "24"}  # 7 and 12 doubled instead of squared
ANSWERS_BY_PROMPT = {
    "What is 7²?": "49",
    "Which expression means 9²?": "choice:c",
    "What is 12²?": "144",
    "square floor": "81",
    "perfect square": "choice:b",
    "64 unit tiles": "8",
    "What is 15²?": "225",
    "121 square cm": "11",
}


@pytest.fixture(scope="module")
def base_url() -> Iterator[str]:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "TUTOR_PROVIDER": "mock", "APP_ENV": "test"}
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
    yield url
    server.terminate()
    server.wait(timeout=5)


@pytest.fixture(scope="module")
def playwright_instance() -> Iterator[Playwright]:
    if not CHROME.exists():
        pytest.skip("Google Chrome is not installed")
    with sync_playwright() as pw:
        yield pw


@pytest.fixture
def page(playwright_instance: Playwright, base_url: str) -> Iterator[Page]:
    browser = playwright_instance.chromium.launch(channel="chrome")
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.on("pageerror", lambda error: pytest.fail(f"page error: {error}"))
    yield page
    browser.close()


def finish_practice_set(page: Page, base_url: str, wrong_first: bool) -> None:
    page.goto(f"{base_url}/practice?set=warmup")
    for number in range(8):
        expect(page.locator("#progress-label")).to_have_text(
            f"Warm-up · Question {number + 1} of 8"
        )
        prompt = page.locator(".item-prompt").inner_text()
        answer = next(a for key, a in ANSWERS_BY_PROMPT.items() if key in prompt)
        if wrong_first and number in WRONG_FIRST:
            page.get_by_label("Your answer").fill(WRONG_FIRST[number])
            page.get_by_role("button", name="Check my answer").click()
            expect(page.get_by_text("Take another look.")).to_be_visible()
            expect(page.locator(".feedback-visual svg")).to_be_visible()
            # A wrong answer is followed by an explanation of the idea, not the answer itself.
            expect(page.get_by_text("Think about it this way")).to_be_visible()
        if answer.startswith("choice:"):
            page.locator(f'input[value="{answer[7:]}"]').check()
        else:
            page.get_by_label("Your answer").fill(answer)
        page.get_by_role("button", name="Check my answer").click()
        expect(page.get_by_text("Correct.")).to_be_visible()
        expect(page.get_by_text("Why it works")).to_be_visible()
        page.get_by_role("button", name="Finish" if number == 7 else "Next question").click()
    expect(page.get_by_text("You finished this set.")).to_be_visible()


def test_lesson_then_practice_then_progress(page: Page, base_url: str) -> None:
    # Explore: the next step stays locked until the learner changes the square.
    page.goto(f"{base_url}/lesson")
    next_button = page.get_by_role("button", name="Next step")
    expect(next_button).to_be_disabled()
    page.get_by_role("button", name="Make the side one longer").click()
    expect(page.locator(".readout")).to_have_text("5 × 5 = 25")
    expect(next_button).to_be_enabled()
    next_button.click()

    # Predict: a wrong prediction gets specific feedback, then the right one.
    page.locator('input[value="b"]').check()
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("corner tile").first).to_be_visible()
    expect(page.locator(".readout")).to_have_text("12 × 12 = 144")
    # The explanation comes right after the first answer, not only the changing picture.
    expect(page.get_by_text("Why it works")).to_be_visible()
    expect(page.get_by_text("Those two strips leave the bottom-right corner empty")).to_be_visible()
    page.locator('input[value="c"]').check()
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()
    next_button.click()

    # Interact: compare 12² with 12 × 2.
    expect(next_button).to_be_disabled()
    page.get_by_role("button", name="Compare 12² with 12 × 2").click()
    expect(page.locator(".contrast")).to_contain_text("12 × 2 = 24 tiles")
    next_button.click()

    # Explain (optional text), then Apply with a corner mistake and a hint.
    page.get_by_label("Say it in your own words").fill("A new row, a new column and one corner.")
    page.get_by_label("Say it in your own words").blur()
    next_button.click()
    page.get_by_label("Your answer").fill("40")
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("counts the corner tile twice")).to_be_visible()
    expect(page.get_by_text("Think about it this way")).to_be_visible()
    page.get_by_role("button", name="Give me a hint (1 of 3)").click()
    expect(page.get_by_text("Hint used")).to_be_visible()
    page.get_by_label("Your answer").fill("39")
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()
    next_button.click()

    # Reflect and finish; the position is remembered after a reload.
    page.get_by_label("I mostly get it").check()
    page.get_by_role("button", name="Finish").click()
    expect(page.get_by_text("Lesson complete")).to_be_visible()
    page.reload()
    expect(page.get_by_text("Lesson complete")).to_be_visible()

    # Two practice sets: one with a first-try mistake, one clean.
    finish_practice_set(page, base_url, wrong_first=True)
    page.get_by_role("button", name="Practise this set again").click()
    finish_practice_set(page, base_url, wrong_first=False)

    # Progress: two points on the curve and a plain-language report.
    page.goto(f"{base_url}/progress")
    expect(page.locator(".chart-point")).to_have_count(2)
    expect(
        page.get_by_role("heading", name="Moving up: 8 of 8 right on the first try.")
    ).to_be_visible()
    page.get_by_text("View as a table").click()
    expect(page.locator(".data-table tbody tr")).to_have_count(2)
    expect(page.locator(".data-table tbody tr").first).to_contain_text("Warm-up")


def test_tutor_stays_on_topic_and_is_labelled_demo(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/practice?set=warmup")
    expect(page.get_by_text("Demo tutor (scripted, not AI)")).to_be_visible()
    page.get_by_label("Ask your tutor").fill("tell me a joke")
    page.get_by_role("button", name="Send").click()
    expect(page.get_by_text("I can only help with what you're studying right now")).to_be_visible()
    page.get_by_role("button", name="Back to the question").click()
    expect(page.get_by_label("Your answer")).to_be_focused()
    page.get_by_label("Ask your tutor").fill("just tell me the answer")
    page.get_by_role("button", name="Send").click()
    expect(page.get_by_text("I won't just hand over the answer")).to_be_visible()
    assert "49" not in page.locator(".tutor-log").inner_text()


def test_model_works_by_keyboard_only(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson")
    slider = page.get_by_label("Side length", exact=True)
    slider.focus()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    expect(page.locator(".readout")).to_have_text("6 × 6 = 36")
    next_button = page.get_by_role("button", name="Next step")
    expect(next_button).to_be_enabled()
    next_button.focus()
    page.keyboard.press("Enter")
    expect(page.get_by_text("Make a prediction to continue.")).to_be_visible()


def test_reduced_motion_removes_animation(playwright_instance: Playwright, base_url: str) -> None:
    browser = playwright_instance.chromium.launch(channel="chrome")
    page = browser.new_context(reduced_motion="reduce").new_page()
    page.goto(f"{base_url}/lesson")
    page.get_by_role("button", name="Show what changed").click()
    duration = page.locator(".tile--new").first.evaluate(
        "e => getComputedStyle(e).animationDuration"
    )
    assert duration in ("0s", "0.001s")
    browser.close()


def test_present_view_enlarges_type(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson")
    normal = page.evaluate("parseFloat(getComputedStyle(document.body).fontSize)")
    page.get_by_role("button", name="Present").click()
    big = page.evaluate("parseFloat(getComputedStyle(document.body).fontSize)")
    assert big >= 24 and big > normal * 1.4
    expect(page.locator("#tutor-panel")).to_be_hidden()


def test_tutor_answers_a_harder_in_scope_question_instead_of_deflecting(
    page: Page, base_url: str
) -> None:
    page.goto(f"{base_url}/practice?set=warmup")
    page.get_by_label("Ask your tutor").fill("how do I imagine -1 x -1")
    page.get_by_role("button", name="Send").click()
    expect(page.get_by_text("(−1) × (−1) = 1")).to_be_visible()


def test_section_bar_stays_in_place_while_the_page_scrolls(page: Page, base_url: str) -> None:
    page.set_viewport_size({"width": 1366, "height": 768})
    page.goto(f"{base_url}/lesson")
    bar = page.locator("#stepper")
    before = bar.bounding_box()
    page.mouse.wheel(0, 900)
    page.wait_for_timeout(300)
    after = bar.bounding_box()
    assert before and after and abs(after["y"] - before["y"]) < 90  # moved only up under the header
    assert page.evaluate("window.scrollY") > 100
    assert 0 <= after["y"] < 140  # still visible at the top


def test_pressed_compare_button_stays_readable(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson")
    page.get_by_role("button", name="Make the side one longer").click()
    page.get_by_role("button", name="Next step").click()
    page.locator('input[value="c"]').check()
    page.get_by_role("button", name="Check my answer").click()
    page.get_by_role("button", name="Next step").click()
    button = page.get_by_role("button", name="Compare 12² with 12 × 2")
    button.click()
    page.wait_for_timeout(600)  # let the colour transition finish
    colours = button.evaluate(
        "e => [getComputedStyle(e).color, getComputedStyle(e).backgroundColor]"
    )

    def luminance(css: str) -> float:
        r, g, b = [int(v) / 255 for v in css[css.index("(") + 1 : css.index(")")].split(",")[:3]]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    light, dark = sorted((luminance(colours[0]), luminance(colours[1])), reverse=True)
    assert (light + 0.05) / (dark + 0.05) >= 4.5


def test_present_view_stays_on_when_changing_page(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson")
    page.get_by_role("button", name="Exit present").or_(
        page.get_by_role("button", name="Present")
    ).click()
    page.goto(f"{base_url}/practice")
    assert page.evaluate("document.documentElement.dataset.present") == "true"


def test_hard_question_asks_how_you_are_thinking_and_replies(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/practice?set=roots")
    page.get_by_label("Your answer").fill("13")
    page.get_by_role("button", name="Check my answer").click()
    page.get_by_role("button", name="Next question").click()
    expect(
        page.get_by_text("Before you solve this, how are you thinking about it?")
    ).to_be_visible()
    page.get_by_role("button", name="Divide 3136 by 2").click()
    expect(page.get_by_text("Take another look at that plan.")).to_be_visible()
    expect(page.get_by_text("A good way to think about it")).to_be_visible()
    # The prompt never blocks: the learner can still answer.
    page.get_by_label("Your answer").fill("56")
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()


def test_progress_survives_a_reload_in_the_middle_of_a_question(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/practice?set=patterns")
    page.get_by_role("button", name="Give me a hint (1 of 2)").click()
    expect(page.get_by_text("Hint used")).to_be_visible()
    page.reload()
    expect(page.get_by_text("Hint used")).to_be_visible()
    page.get_by_role("radio").nth(0).check()
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Take another look.")).to_be_visible()
    page.reload()
    page.locator('input[value="c"]').check()
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()
    attempts = page.evaluate("JSON.parse(localStorage.getItem('slj.progress.v1')).attempts")
    assert [a["attempt_no"] for a in attempts] == [1, 2]  # numbering continues after the reload
    assert attempts[1]["hints_used"] == 1 and attempts[0]["response"] == "a"
