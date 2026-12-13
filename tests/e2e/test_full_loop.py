"""End-to-end test of the whole learning loop in a real browser (installed Google Chrome).

Run with: pytest tests/e2e -m e2e   (skipped automatically if Chrome is not installed)
"""

import json
import os
import re
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Page, Playwright, expect, sync_playwright

pytestmark = pytest.mark.e2e
ROOT = Path(__file__).resolve().parents[2]
CHROME = Path("/Applications/Google Chrome.app")

_CONTENT = json.loads((ROOT / "content/cbse/class8/square-numbers.json").read_text())
# Practice sets are adaptive, so the test finds each shown question's answer in the content.
ITEM_BY_PROMPT = {i["prompt"]: i for i in _CONTENT["concept"]["items"] if i["role"] == "practice"}


def is_flawed(prompt: str) -> bool:
    return bool(ITEM_BY_PROMPT[prompt].get("variant") == "flawed")


def answer_for(prompt: str) -> str:
    item = ITEM_BY_PROMPT[prompt]
    return (
        f"choice:{item['correct_option']}"
        if item["type"] == "multiple_choice"
        else str(item["answer"])
    )


def wrong_for(prompt: str) -> str | None:
    """A known wrong numeric answer (a doubled or halved value), if the item has one."""
    for rule in ITEM_BY_PROMPT[prompt].get("misconceptions", []):
        if rule["kind"] == "double":
            return str(Decimal(str(rule["base"])) * 2)
    return None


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
    # These tests cover the learning loop as a guest; the sign-in flow has its own tests.
    context.add_init_script("localStorage.setItem('slj.guest.v1', '1')")
    page = context.new_page()
    page.on("pageerror", lambda error: pytest.fail(f"page error: {error}"))
    yield page
    browser.close()


def finish_practice_set(page: Page, base_url: str, wrong_first: bool) -> int:
    """Answer every question of the set (all right, or the first two numeric ones wrong first).
    Returns how many questions the set had."""
    page.goto(f"{base_url}/practice?set=squares")
    seen = 0
    wrong_left = 2 if wrong_first else 0
    while not page.get_by_text("You finished this set.").is_visible():
        seen += 1
        expect(page.locator("#progress-label")).to_contain_text(f"Question {seen} of")
        prompt = page.locator(".item-prompt").inner_text().strip()
        answer = answer_for(prompt)
        if is_flawed(prompt):
            page.get_by_label("Your answer").fill(answer)
            page.get_by_role("button", name="Check my answer").click()
            expect(page.get_by_text("This was actually a flawed question")).to_be_visible()
            page.get_by_role("button", name=re.compile("Finish|Next question")).click()
            page.wait_for_timeout(150)
            continue
        wrong = wrong_for(prompt) if wrong_left else None
        if wrong and not answer.startswith("choice:"):
            wrong_left -= 1
            page.get_by_label("Your answer").fill(wrong)
            page.get_by_role("button", name="Check my answer").click()
            expect(page.get_by_text("Take another look.")).to_be_visible()
            expect(page.get_by_text("Think about it this way")).to_be_visible()
        if answer.startswith("choice:"):
            page.locator(f'input[value="{answer[7:]}"]').check()
        else:
            page.get_by_label("Your answer").fill(answer)
        page.get_by_role("button", name="Check my answer").click()
        expect(page.get_by_text("Correct.")).to_be_visible()
        expect(page.get_by_text("Why it works")).to_be_visible()
        page.get_by_role("button", name=re.compile("Finish|Next question")).click()
        page.wait_for_timeout(150)
    return seen


def skip_to_question(page: Page, text: str) -> None:
    """The plan picks the order, so answer questions correctly until the wanted one is shown."""
    for _ in range(15):
        prompt = page.locator(".item-prompt").inner_text().strip()
        if text in prompt:
            return
        answer = answer_for(prompt)
        if answer.startswith("choice:"):
            page.locator(f'input[value="{answer[7:]}"]').check()
        else:
            page.get_by_label("Your answer").fill(answer)
        page.get_by_role("button", name="Check my answer").click()
        if is_flawed(prompt):
            expect(page.get_by_text("This was actually a flawed question")).to_be_visible()
        else:
            expect(page.get_by_text("Correct.")).to_be_visible()
        page.get_by_role("button", name=re.compile("Finish|Next question")).click()
    raise AssertionError(f"question {text!r} never came up")


def test_lesson_then_practice_then_progress(page: Page, base_url: str) -> None:
    # Explore: the next step stays locked until the learner changes the square.
    page.goto(f"{base_url}/lesson/squares")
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
    expect(page.locator("#report-title")).to_have_text(
        re.compile(r"Squares: numbers as tiles: moving up, (\d+) of \1 right on the first try")
    )
    page.get_by_text("View as a table").click()
    expect(page.locator(".data-table tbody tr")).to_have_count(2)
    expect(page.locator(".data-table tbody tr").first).to_contain_text("Squares: numbers as tiles")


def test_tutor_stays_on_topic_and_is_labelled_demo(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/practice?set=squares")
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
    page.goto(f"{base_url}/lesson/squares")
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
    context = browser.new_context(reduced_motion="reduce")
    context.add_init_script("localStorage.setItem('slj.guest.v1', '1')")
    page = context.new_page()
    page.goto(f"{base_url}/lesson/squares")
    page.get_by_role("button", name="Show what changed").click()
    duration = page.locator(".tile--new").first.evaluate(
        "e => getComputedStyle(e).animationDuration"
    )
    assert duration in ("0s", "0.001s")
    browser.close()


def test_present_view_enlarges_type(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson/squares")
    normal = page.evaluate("parseFloat(getComputedStyle(document.body).fontSize)")
    page.get_by_role("button", name="Present").click()
    big = page.evaluate("parseFloat(getComputedStyle(document.body).fontSize)")
    assert big >= 24 and big > normal * 1.4
    expect(page.locator("#tutor-panel")).to_be_hidden()


def test_tutor_answers_a_harder_in_scope_question_instead_of_deflecting(
    page: Page, base_url: str
) -> None:
    page.goto(f"{base_url}/practice?set=squares")
    page.get_by_label("Ask your tutor").fill("how do I imagine -1 x -1")
    page.get_by_role("button", name="Send").click()
    expect(page.get_by_text("(−1) × (−1) = 1")).to_be_visible()


def test_section_bar_stays_in_place_while_the_page_scrolls(page: Page, base_url: str) -> None:
    page.set_viewport_size({"width": 1366, "height": 768})
    page.goto(f"{base_url}/lesson/squares")
    bar = page.locator("#stepper")
    before = bar.bounding_box()
    page.mouse.wheel(0, 900)
    page.wait_for_timeout(300)
    after = bar.bounding_box()
    assert before and after and abs(after["y"] - before["y"]) < 90  # moved only up under the header
    assert page.evaluate("window.scrollY") > 100
    assert 0 <= after["y"] < 140  # still visible at the top


def test_pressed_compare_button_stays_readable(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson/squares")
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
    page.goto(f"{base_url}/lesson/squares")
    page.get_by_role("button", name="Exit present").or_(
        page.get_by_role("button", name="Present")
    ).click()
    page.goto(f"{base_url}/practice")
    assert page.evaluate("document.documentElement.dataset.present") == "true"


def test_hard_question_asks_how_you_are_thinking_and_replies(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/practice?set=pairing-roots")
    skip_to_question(page, "Find √3136")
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
    page.goto(f"{base_url}/practice?set=prime-factors")
    page.get_by_role("button", name="Give me a hint (1 of 2)").click()
    expect(page.get_by_text("Hint used")).to_be_visible()
    page.reload()
    expect(page.get_by_text("Hint used")).to_be_visible()
    page.locator('input[value="a"]').check()
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Take another look.")).to_be_visible()
    page.reload()
    page.locator('input[value="b"]').check()
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()
    attempts = page.evaluate("JSON.parse(localStorage.getItem('slj.progress.v1')).attempts")
    assert [a["attempt_no"] for a in attempts] == [1, 2]  # numbering continues after the reload
    assert attempts[1]["hints_used"] == 1 and attempts[0]["response"] == "a"


# ---- the learning path and every lesson's picture ------------------------------------------------
def test_learning_path_lists_lessons_and_hides_lessons_that_are_not_built(
    page: Page, base_url: str
) -> None:
    page.goto(f"{base_url}/learn")
    expect(page.get_by_role("heading", name="Square roots: undoing a square")).to_be_visible()
    expect(
        page.get_by_role("heading", name="Prime numbers and prime factorisation")
    ).to_be_visible()
    expect(page.get_by_role("heading", name="Exponents and powers")).to_be_visible()
    expect(page.locator(".path-item")).to_have_count(11)
    page.get_by_role("link", name="Start").first.click()
    expect(page).to_have_url(f"{base_url}/lesson/squares")


def test_wrong_answer_in_practice_points_back_to_the_lesson(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/practice?set=pairing-roots")
    page.get_by_label("Your answer").fill("1568")
    page.get_by_role("button", name="Check my answer").click()
    page.get_by_role("link", name="Review the lesson").click()
    expect(page).to_have_url(f"{base_url}/lesson/pairing-roots")


def _walk(
    page: Page,
    base_url: str,
    lesson: str,
    *,
    explore: Callable[[Page], None],
    predict: str,
    interact: Callable[[Page], None],
    apply: str,
) -> None:
    page.goto(f"{base_url}/lesson/{lesson}")
    page.evaluate("localStorage.clear()")
    page.reload()
    nxt = page.get_by_role("button", name="Next step")
    expect(nxt).to_be_disabled()
    explore(page)
    expect(nxt).to_be_enabled()
    expect(page.locator("#stage-panel")).not_to_contain_text("null")
    nxt.click()
    # While predicting, the picture is covered so it cannot give the answer away.
    expect(page.get_by_text("Make your prediction first")).to_be_visible()
    expect(page.locator("#model")).to_be_hidden()
    expect(page.locator("#stage-panel")).not_to_contain_text("null")
    page.locator(f'input[value="{predict}"]').check()
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Why it works")).to_be_visible()
    expect(page.locator("#model")).to_be_visible()
    nxt.click()
    expect(nxt).to_be_disabled()
    interact(page)
    expect(nxt).to_be_enabled()
    nxt.click()
    expect(page.locator("#stage-panel")).not_to_contain_text("null")
    # The Explain step teaches: several blocks, with at least one worked example and a shortcut.
    expect(page.locator(".theory-block").first).to_be_visible()
    assert page.locator(".theory-block").count() >= 4
    assert page.locator(".illus svg").count() >= 1
    expect(page.get_by_text("Shortcut").first).to_be_visible()
    nxt.click()
    expect(page.locator("#stage-panel")).not_to_contain_text("null")
    page.get_by_label("Your answer").fill(apply)
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()
    nxt.click()
    page.get_by_label("I mostly get it").check()
    page.get_by_role("button", name="Finish").click()
    expect(page.get_by_text("Lesson complete")).to_be_visible()


def test_square_roots_lesson(page: Page, base_url: str) -> None:
    def explore(p: Page) -> None:
        p.get_by_role("button", name="Make the side one longer").click()

    def interact(p: Page) -> None:
        for tiles, steps in (("16 tiles", 1), ("25 tiles", 1), ("50 tiles", 2)):
            p.get_by_role("button", name=tiles, exact=True).click()
            for _ in range(steps):
                p.get_by_role("button", name="Make the side one longer").click()
        expect(p.get_by_text("✓ Tried 50 tiles")).to_be_visible()

    _walk(
        page, base_url, "square-roots", explore=explore, predict="b", interact=interact, apply="14"
    )


def test_prime_factorisation_lesson_and_factor_tree(page: Page, base_url: str) -> None:
    def build(p: Page) -> None:
        for _ in range(8):
            if p.locator(".readout--line").is_visible():
                break
            p.get_by_role("button", name="Show me the next split").click()

    def explore(p: Page) -> None:
        build(p)
        expect(p.locator(".readout--line")).to_have_text("36 = 2 × 2 × 3 × 3 = 2² × 3²")

    def interact(p: Page) -> None:
        build(p)
        p.get_by_role("group", name="Number to factorise").get_by_role("button", name="84").click()
        build(p)
        expect(p.locator(".readout--line")).to_have_text("84 = 2 × 2 × 3 × 7 = 2² × 3 × 7")

    _walk(
        page, base_url, "prime-factors", explore=explore, predict="c", interact=interact, apply="6"
    )


def test_pairing_lesson_pairs_tiles_by_hand_and_finds_the_root(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson/pairing-roots")
    tiles = page.locator(".pair-tile")
    # Tapping two different primes explains why they cannot pair.
    two = page.get_by_role("button", name="2, not paired").first
    three = page.get_by_role("button", name="3, not paired").first
    two.click()
    three.click()
    expect(page.get_by_text("2 and 3 are different, so they cannot be a pair.")).to_be_visible()
    page.get_by_role("button", name="Pair them for me").click()
    page.get_by_role("button", name="Take one from each pair").click()
    expect(page.locator(".readout--line")).to_have_text("√324 = 2 × 3 × 3 = 18")
    assert tiles.count() == 6

    def explore(p: Page) -> None:
        p.get_by_role("button", name="Pair them for me").click()

    def interact(p: Page) -> None:
        for number in ("324", "256"):
            p.get_by_role("group", name="Number to take the root of").get_by_role(
                "button", name=number
            ).click()
            p.get_by_role("button", name="Pair them for me").click()
            p.get_by_role("button", name="Take one from each pair").click()

    _walk(
        page, base_url, "pairing-roots", explore=explore, predict="b", interact=interact, apply="42"
    )


def test_perfect_square_lesson_multiply_and_divide(page: Page, base_url: str) -> None:
    def explore(p: Page) -> None:
        p.get_by_role("button", name="× 3", exact=True).click()
        expect(p.get_by_text("144 is a perfect square: √144 = 12")).to_be_visible()

    def interact(p: Page) -> None:
        p.get_by_role("group", name="Starting number").get_by_role("button", name="252").click()
        p.get_by_role("button", name="÷ 7", exact=True).click()
        expect(p.get_by_text("36 is a perfect square")).to_be_visible()

    _walk(
        page,
        base_url,
        "perfect-square-fix",
        explore=explore,
        predict="b",
        interact=interact,
        apply="5",
    )


def test_estimating_roots_lesson(page: Page, base_url: str) -> None:
    def explore(p: Page) -> None:
        p.get_by_role("button", name="Make the lower number one bigger").click()

    def interact(p: Page) -> None:
        for number in ("50", "200", "750"):
            p.get_by_role("group", name="Number to trap").get_by_role(
                "button", name=number, exact=True
            ).click()
            for _ in range(3):
                p.get_by_role("button", name="Make the lower number one bigger").click()
        expect(p.get_by_text("✓ Trapped three different numbers")).to_be_visible()

    _walk(
        page,
        base_url,
        "estimating-roots",
        explore=explore,
        predict="c",
        interact=interact,
        apply="25",
    )


def test_long_division_lesson_steps_come_from_the_server(page: Page, base_url: str) -> None:
    def run_to_the_end(p: Page) -> None:
        step = p.locator(".model-card .btn--primary")  # "Next move", and "Finish" on the last move
        for _ in range(8):
            if step.is_disabled():
                break
            step.click()

    def explore(p: Page) -> None:
        p.get_by_role("button", name="Next move").click()
        expect(p.get_by_text("5 | 29").first).to_be_visible()

    def interact(p: Page) -> None:
        run_to_the_end(p)
        expect(p.get_by_text("so √529 = 23.")).to_be_visible()
        p.get_by_role("group", name="Number to take the root of").get_by_role(
            "button", name="12.96"
        ).click()
        expect(p.locator(".ld-step")).to_have_count(1)  # the new steps have loaded
        run_to_the_end(p)
        expect(p.get_by_text("so √12.96 = 3.6.")).to_be_visible()

    _walk(
        page, base_url, "long-division", explore=explore, predict="b", interact=interact, apply="64"
    )


def test_story_sums_lesson_decodes_stories(page: Page, base_url: str) -> None:
    def explore(p: Page) -> None:
        p.get_by_role("button", name="Story 1", exact=True).click()

    def interact(p: Page) -> None:
        p.get_by_role("button", name="How many rows there are (the side of the square)").click()
        p.get_by_role("button", name="Take a square root", exact=True).click()
        expect(p.get_by_text("There are 45 rows.")).to_be_visible()
        p.get_by_role("button", name="Story 2", exact=True).click()
        p.get_by_role(
            "button", name="How many more students are needed to complete the next square"
        ).click()
        p.get_by_role("button", name="Go up to the next perfect square and subtract 1000").click()
        expect(p.get_by_text("1024 − 1000 = 24.")).to_be_visible()

    _walk(page, base_url, "story-sums", explore=explore, predict="b", interact=interact, apply="43")


def test_patterns_lesson(page: Page, base_url: str) -> None:
    def explore(p: Page) -> None:
        p.get_by_role("button", name="number of odd numbers one bigger").click()

    def interact(p: Page) -> None:
        tabs = p.get_by_role("group", name="Pattern")
        tabs.get_by_role("button", name="Last digits").click()
        for digit in ("1", "2", "3"):
            p.get_by_role("button", name=f"A number ending in {digit}").click()
        tabs.get_by_role("button", name="Gaps between squares").click()
        p.get_by_role("button", name="n one bigger").click()
        expect(p.get_by_text("There are 49 numbers between 25 and 36")).to_be_hidden()

    _walk(
        page,
        base_url,
        "patterns-shortcuts",
        explore=explore,
        predict="b",
        interact=interact,
        apply="2499",
    )


def test_cubes_lesson(page: Page, base_url: str) -> None:
    def explore(p: Page) -> None:
        p.get_by_role("button", name="Make the cube one bigger").click()
        expect(p.get_by_text("4 × 4 × 4 = 64 small cubes")).to_be_visible()

    def interact(p: Page) -> None:
        p.get_by_role("button", name="Make the cube one bigger").click()
        p.get_by_role("group", name="Activity").get_by_role(
            "button", name="Group in threes"
        ).click()
        for number in ("216", "1728"):
            p.get_by_role("group", name="Number to take the cube root of").get_by_role(
                "button", name=number
            ).click()
            p.get_by_role("button", name="Group them for me").click()
            p.get_by_role("button", name="Take one from each triple").click()
        expect(p.get_by_text("∛1728 = 2 × 2 × 3 = 12")).to_be_visible()

    _walk(page, base_url, "cubes", explore=explore, predict="b", interact=interact, apply="15")


def test_exponents_lesson(page: Page, base_url: str) -> None:
    def explore(p: Page) -> None:
        p.get_by_role("button", name="Go one step down the ladder").click()

    def interact(p: Page) -> None:
        # The ladder was taken to 2⁻³ when the prediction was revealed.
        expect(p.get_by_text("2⁻³ = 1/8: every step down divides by 2.")).to_be_visible()
        p.get_by_role("group", name="Activity").get_by_role("button", name="Same base").click()
        for label, power_group in (
            ("2^a = 4^3", "4 is 2 to the power of"),
            ("3^a = 9^2", "9 is 3 to the power of"),
            ("5^a = 25^3", "25 is 5 to the power of"),
        ):
            p.get_by_role("group", name="Equation").get_by_role("button", name=label).click()
            p.get_by_role("group", name=power_group).get_by_role(
                "button", name="2", exact=True
            ).click()
        expect(p.get_by_text("So a = 6.")).to_be_visible()

    _walk(page, base_url, "exponents", explore=explore, predict="b", interact=interact, apply="6")


def test_a_fraction_is_accepted_as_an_answer(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/practice?set=exponents")
    skip_to_question(page, "Evaluate 5⁻²")
    page.get_by_label("Your answer").fill("1/25")
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()


def _open_stage(page: Page, base_url: str, lesson: str, stage: str) -> None:
    """Jump straight to a stage by saving lesson progress on the device, as a returning learner."""
    page.goto(f"{base_url}/lesson/{lesson}")
    state = {
        "stage": stage,
        "evidence": ["model_touched", "prediction_submitted", "interact_done"],
        "completed": False,
    }
    page.evaluate(
        "([lesson, state]) => localStorage.setItem('slj.progress.v1', JSON.stringify("
        "{version: 3, attempts: [], lessons: {[lesson]: {state, explanation: '', reflection: null}}, "
        "practice: {sets: {}}, items: {}}))",
        [lesson, state],
    )
    page.reload()


@pytest.mark.parametrize("lesson", ["estimating-roots", "long-division", "story-sums"])
def test_number_line_labels_fit_inside_their_picture(
    page: Page, base_url: str, lesson: str
) -> None:
    _open_stage(page, base_url, lesson, "explain")
    expect(page.locator(".numline").first).to_be_visible()
    boxes = page.evaluate(
        """() => [...document.querySelectorAll('svg.numline')].flatMap((svg) => {
            const vb = svg.viewBox.baseVal;
            return [...svg.querySelectorAll('text')].map((t) => {
                const b = t.getBBox();
                return {text: t.textContent, left: b.x - vb.x, right: vb.x + vb.width - (b.x + b.width)};
            });
        })"""
    )
    assert boxes, "no labels found"
    cut_off = [b for b in boxes if b["left"] < 0 or b["right"] < 0]
    assert cut_off == []


def test_number_line_labels_fit_for_the_widest_numbers(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson/estimating-roots")
    page.get_by_role("group", name="Number to trap").get_by_role("button", name="3000").click()
    for _ in range(3):
        page.get_by_role("button", name="Make the lower number one bigger").click()
    boxes = page.evaluate(
        """() => { const svg = document.querySelector('svg.numline'); const vb = svg.viewBox.baseVal;
        return [...svg.querySelectorAll('text')].map((t) => { const b = t.getBBox();
        return Math.min(b.x - vb.x, vb.x + vb.width - (b.x + b.width)); }); }"""
    )
    assert min(boxes) >= 0


def test_progress_page_names_every_lesson_and_trends_stay_within_a_lesson(
    page: Page, base_url: str
) -> None:
    def session(sid: str, day: int, group: str, correct: list[bool]) -> list[dict[str, object]]:
        return [
            {"session_id": sid, "item_id": f"{group}-{i}", "correct": ok, "attempt_no": 1, "hints_used": 0,
             "misconception_tags": [], "ts": f"2026-11-{day:02d}T10:00:00Z", "source": "practice", "group": group}
            for i, ok in enumerate(correct)
        ]  # fmt: skip

    attempts = (
        session("a", 20, "squares", [True, True, True, True])
        + session("b", 21, "cubes", [False, False, True, True])
        + session("c", 22, "exponents", [True, False, True, True])
        + session("d", 23, "long-division", [True, True, False, True])
        + session("e", 24, "story-sums", [True, True, True, False])
        + session("f", 25, "prime-factors", [True, True, True, True])
    )
    page.goto(f"{base_url}/progress")
    page.evaluate(
        "(attempts) => localStorage.setItem('slj.progress.v1', JSON.stringify({version: 3, attempts, "
        "lessons: {}, practice: {sets: {}}, items: {}}))",
        attempts,
    )
    page.reload()
    expect(page.locator(".chart-point")).to_have_count(6)
    page.get_by_text("View as a table").click()
    cells = page.locator(".data-table tbody tr td:nth-child(3)").all_inner_texts()
    assert all(c.strip() for c in cells) and len(set(cells)) == 6  # a name for every lesson
    assert "Cubes and cube roots" in cells and "Exponents and powers" in cells
    # Different lessons are never drawn as one trend: no lines at all, because each has one session.
    expect(page.locator(".chart-line")).to_have_count(0)
    headline = page.locator("#report-title").inner_text()
    assert headline.startswith("Prime numbers and prime factorisation: first practice session")
    assert "dip" not in headline and "moving up" not in headline
    labels = page.evaluate(
        """() => [...document.querySelectorAll('.chart-label--run')].map((t) => { const b = t.getBBox(); return [b.x, b.x + b.width]; })"""
    )
    labels.sort()
    assert all(labels[i][1] <= labels[i + 1][0] + 1 for i in range(len(labels) - 1)), (
        "chart labels overlap"
    )


def test_tutor_header_names_the_lesson(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson/cubes")
    expect(page.get_by_text("Tutor · helps with: Cubes and cube roots")).to_be_visible()
    page.goto(f"{base_url}/lesson/exponents")
    expect(page.get_by_text("Tutor · helps with: Exponents and powers")).to_be_visible()
    page.goto(f"{base_url}/practice?set=prime-factors")
    expect(page.get_by_text("helps with: Prime numbers and prime factorisation")).to_be_visible()


def test_tutor_explains_negative_exponents_with_the_right_note(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson/exponents")
    page.get_by_label("Ask your tutor").fill("what is a negative exponent")
    page.get_by_role("button", name="Send").click()
    expect(page.get_by_text("each step down divides by 2").first).to_be_visible()
    expect(page.locator(".tutor-log")).not_to_contain_text("flipping")


# ---- adaptive learning (Phase 3) ---------------------------------------------------------------
def test_practice_explains_why_these_questions_and_resumes_the_same_set(
    page: Page, base_url: str
) -> None:
    page.goto(f"{base_url}/practice?set=cubes")
    expect(page.get_by_role("region", name="Why these questions")).to_be_visible()
    first = page.locator(".item-prompt").inner_text()
    prompt = first.strip()
    answer = answer_for(prompt)
    if answer.startswith("choice:"):
        page.locator(f'input[value="{answer[7:]}"]').check()
    else:
        page.get_by_label("Your answer").fill(answer)
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()
    page.get_by_role("button", name=re.compile("Finish|Next question")).click()
    second = page.locator(".item-prompt").inner_text()
    page.reload()  # the same questions, in the same order, from where the learner was
    expect(page.locator(".item-prompt")).to_have_text(second)
    assert second != first


def test_learning_path_shows_mastery_and_one_next_step(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/learn")
    expect(page.locator(".next-card")).to_be_visible()
    expect(page.locator(".next-card")).to_contain_text("Squares")
    finish_practice_set(page, base_url, wrong_first=False)
    page.goto(f"{base_url}/learn")
    expect(page.locator(".mastery-chip").first).to_be_visible()
    text = page.locator("body").inner_text()
    assert "null" not in text and "undefined" not in text


# ---- bug fixes reported after Phase 3 ----------------------------------------------------------
def test_compare_picture_stays_small_and_correct_for_a_tiny_square(
    page: Page, base_url: str
) -> None:
    _open_stage(page, base_url, "squares", "interact")
    page.get_by_role("button", name="Compare 12² with 12 × 2").click()
    page.get_by_label("Side length", exact=True).fill("1")
    svg = page.locator(".contrast-svg")
    expect(svg).to_be_visible()
    labels = svg.locator("text").all_text_contents()
    assert labels == ["1²", "1 × 2"]  # not 2², and short enough not to overlap
    box = svg.bounding_box()
    assert box is not None and box["width"] <= 300  # a small square never gives a huge picture
    boxes = [t.bounding_box() for t in svg.locator("text").all()]
    assert boxes[0] and boxes[1] and boxes[0]["x"] + boxes[0]["width"] < boxes[1]["x"]


def test_progress_table_shows_first_try_share_not_mastery(page: Page, base_url: str) -> None:
    attempts = [
        {"session_id": "s1", "item_id": f"sq-p{i}", "correct": i != 5, "attempt_no": 1,
         "hints_used": 0, "misconception_tags": [], "ts": f"2026-12-01T10:0{i}:00Z",
         "source": "practice", "group": "squares"}
        for i in range(1, 7)
    ]  # fmt: skip
    page.goto(f"{base_url}/progress")
    page.evaluate(
        "(a) => localStorage.setItem('slj.progress.v1', JSON.stringify("
        "{version: 3, attempts: a, lessons: {}, practice: {sets: {}}, items: {}}))",
        attempts,
    )
    page.reload()
    page.get_by_text("View as a table").click()
    expect(page.locator(".data-table tbody tr").first).to_contain_text("5 of 6 (83%)")


# ---- Phase 4: traps and flawed questions ------------------------------------------------------
def _seed_a_strong_squares_history(page: Page, base_url: str) -> None:
    """A learner who has done well on squares, so later sets can include traps and catches."""
    ids = [i["id"] for i in _CONTENT["concept"]["items"]
           if i["group"] == "squares" and i["role"] == "practice"
           and i.get("variant", "core") == "core"]  # fmt: skip
    attempts = [
        {"session_id": "old", "item_id": ids[k % len(ids)], "correct": True, "attempt_no": 1,
         "hints_used": 0, "misconception_tags": [], "ts": f"2026-11-30T10:0{k}:00Z",
         "source": "practice", "group": "squares", "time_ms": 8000}
        for k in range(6)
    ]  # fmt: skip
    page.goto(f"{base_url}/progress")
    page.evaluate(
        "(a) => localStorage.setItem('slj.progress.v1', JSON.stringify("
        "{version: 3, attempts: a, lessons: {}, practice: {sets: {}}, items: {}}))",
        attempts,
    )


def test_every_question_has_the_flag_button_and_a_valid_one_is_fine(
    page: Page, base_url: str
) -> None:
    page.goto(f"{base_url}/practice?set=squares")
    flag = page.get_by_role("button", name="Something's wrong with this question")
    expect(flag).to_be_visible()
    flag.click()
    expect(page.get_by_text("This one is fine.")).to_be_visible()
    prompt = page.locator(".item-prompt").inner_text().strip()  # still answerable, no penalty
    page.get_by_label("Your answer").fill(answer_for(prompt))
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()


def test_a_flawed_question_is_revealed_positively_after_the_learner_answers(
    page: Page, base_url: str
) -> None:
    _seed_a_strong_squares_history(page, base_url)
    page.goto(f"{base_url}/practice?set=squares")
    skip_to_question(page, "The side of a square is −7 cm")
    # The learner is asked what they think before answering.
    expect(
        page.get_by_text("Before you solve this, how are you thinking about it?")
    ).to_be_visible()
    page.get_by_role("button", name="Use the method from the lesson").click()
    expect(page.get_by_text("Go ahead and try it")).to_be_visible()
    page.get_by_label("Your answer").fill("49")
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Nice try! This was actually a flawed question.")).to_be_visible()
    expect(page.get_by_text("a length can never be negative")).to_be_visible()
    expect(page.locator(".explain-card--catch svg")).to_be_visible()
    expect(page.get_by_text("Correct.")).to_have_count(0)  # never marked right or wrong
    expect(page.get_by_role("button", name=re.compile("Next question|Finish"))).to_be_visible()
    page.reload()  # the reveal comes back after a reload
    expect(page.get_by_text("a length can never be negative")).to_be_visible()


def test_spotting_the_catch_before_answering_earns_a_quiet_mark(page: Page, base_url: str) -> None:
    _seed_a_strong_squares_history(page, base_url)
    page.goto(f"{base_url}/practice?set=squares")
    skip_to_question(page, "The side of a square is −7 cm")
    page.get_by_role("button", name="Something's wrong with this question").click()
    expect(page.get_by_text("You spotted the catch!")).to_be_visible()
    expect(page.get_by_text("a length can never be negative")).to_be_visible()
    page.goto(f"{base_url}/progress")
    expect(page.get_by_text("spotted 1 of them before answering")).to_be_visible()
    page.goto(f"{base_url}/practice?set=squares")  # not in the learning curve or mastery


def test_naming_the_catch_in_the_thinking_prompt_counts_as_spotting_it(
    page: Page, base_url: str
) -> None:
    _seed_a_strong_squares_history(page, base_url)
    page.goto(f"{base_url}/practice?set=squares")
    skip_to_question(page, "The side of a square is −7 cm")
    page.get_by_label("Say it in your own words").or_(
        page.locator('input[id^="plan-"]')
    ).first.fill("a side can't be negative")
    page.get_by_role("button", name="Send").first.click()
    expect(page.get_by_text("You spotted the catch!")).to_be_visible()


def test_a_trap_names_the_wrong_step_and_explains_the_trap_afterwards(
    page: Page, base_url: str
) -> None:
    _seed_a_strong_squares_history(page, base_url)
    page.goto(f"{base_url}/practice?set=squares")
    skip_to_question(page, "14 by 14 square of tiles")
    page.get_by_label("Your answer").fill("30")
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("counted twice")).to_be_visible()
    page.get_by_label("Your answer").fill("29")
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()
    expect(page.get_by_text("The trap was the corner tile")).to_be_visible()


# ---- Phase 5: remembered values and insights --------------------------------------------------
def _answer_and_next(page: Page) -> None:
    prompt = page.locator(".item-prompt").inner_text().strip()
    answer = answer_for(prompt)
    if answer.startswith("choice:"):
        page.locator(f'input[value="{answer[7:]}"]').check()
    else:
        page.get_by_label("Your answer").fill(answer)
    page.get_by_role("button", name="Check my answer").click()
    if is_flawed(prompt):
        expect(page.get_by_text("This was actually a flawed question")).to_be_visible()
    else:
        expect(page.get_by_text("Correct.")).to_be_visible()
    page.get_by_role("button", name=re.compile("Finish|Next question")).click()


def test_a_value_is_stored_then_comes_back_and_a_reminder_is_a_small_hint(
    page: Page, base_url: str
) -> None:
    _seed_a_strong_squares_history(page, base_url)
    page.goto(f"{base_url}/practice?set=squares")
    skip_to_question(page, "What is 12²?")
    page.get_by_label("Your answer").fill("144")
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()
    expect(page.get_by_text("Remember this answer")).to_be_visible()
    expect(page.locator(".remember-card__value")).to_have_text("12² = 144")
    page.get_by_role("button", name=re.compile("Finish|Next question")).click()
    # Questions go by and the value is not on screen any more.
    assert "144" not in page.locator("main").inner_text()
    skip_to_question(page, "Use the answer you were asked to remember. Add 25")
    assert "144" not in page.locator("main").inner_text()  # hidden: the learner must recall it
    page.get_by_role("button", name=re.compile("Remind me")).click()
    expect(page.get_by_text("Earlier you found that 12² = 144.")).to_be_visible()
    expect(page.get_by_text("Reminder used")).to_be_visible()
    page.get_by_label("Your answer").fill("169")
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()
    expect(page.get_by_text("A reminder or a second try is completely fine")).to_be_visible()
    attempts = page.evaluate("JSON.parse(localStorage.getItem('slj.progress.v1')).attempts")
    reuse = [a for a in attempts if a["item_id"] == "sq-r1"]
    assert reuse and reuse[-1]["hints_used"] == 1  # the reminder is a hint used


def test_remembering_without_help_is_recorded_and_shown_in_the_report(
    page: Page, base_url: str
) -> None:
    _seed_a_strong_squares_history(page, base_url)
    page.goto(f"{base_url}/practice?set=squares")
    skip_to_question(page, "What is 12²?")
    _answer_and_next(page)
    skip_to_question(page, "Use the answer you were asked to remember. Add 25")
    page.get_by_label("Your answer").fill("169")
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("You remembered it without any help.")).to_be_visible()
    page.goto(f"{base_url}/progress")
    expect(page.get_by_text("Recall and reasoning")).to_be_visible()
    expect(page.get_by_text("A stored value now comes back after about")).to_be_visible()


def test_the_odd_option_works_on_a_valid_question_and_gives_nothing_away(
    page: Page, base_url: str
) -> None:
    page.goto(f"{base_url}/practice?set=pairing-roots")
    skip_to_question(page, "Find √3136")
    page.get_by_role("button", name="Something about the question looks odd to me").click()
    expect(page.get_by_text("Nothing is wrong with this question")).to_be_visible()
    page.get_by_label("Your answer").fill("56")  # the question is still there to answer
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()


def test_the_odd_option_on_a_flawed_question_spots_the_catch(page: Page, base_url: str) -> None:
    _seed_a_strong_squares_history(page, base_url)
    page.goto(f"{base_url}/practice?set=squares")
    skip_to_question(page, "The side of a square is −7 cm")
    expect(
        page.get_by_text("Before you solve this, how are you thinking about it?")
    ).to_be_visible()
    page.get_by_role("button", name="Something about the question looks odd to me").click()
    expect(page.get_by_text("You spotted the catch!")).to_be_visible()


def test_a_typed_thought_that_only_restates_the_question_is_not_credited(
    page: Page, base_url: str
) -> None:
    _seed_a_strong_squares_history(page, base_url)
    page.goto(f"{base_url}/practice?set=squares")
    skip_to_question(page, "The side of a square is −7 cm")
    page.locator('input[id^="plan-"]').fill("multiply minus 7 by minus 7")
    page.get_by_role("button", name="Send").first.click()
    expect(page.get_by_text("Go ahead and try it")).to_be_visible()
    expect(page.get_by_text("You spotted the catch!")).to_have_count(0)
    page.get_by_label("Your answer").fill("49")
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Nice try! This was actually a flawed question.")).to_be_visible()


# ---- the home page: subject, chapter, level ---------------------------------------------------
def pick(page: Page, key: str) -> None:
    page.locator(f'.wcard[data-key="{key}"]').click()


def press_continue(page: Page) -> None:
    page.get_by_role("button", name="Continue").click()


def test_home_asks_subject_then_chapter_then_level_and_opens_the_chapter(
    page: Page, base_url: str
) -> None:
    page.goto(base_url)
    expect(page.get_by_role("heading", name="What do you want to learn?")).to_be_visible()
    expect(page.get_by_role("button", name="Continue")).to_be_disabled()  # nothing picked yet
    expect(page.locator(".wcard--subject")).to_have_count(4)  # maths, physics, chemistry, biology
    expect(page.locator(".wcard--soon")).to_have_count(3)
    for other in ("physics", "chemistry", "biology"):  # coming soon: they cannot be picked
        page.locator(f'.wcard[data-key="{other}"]').click(force=True)
        expect(page.get_by_role("button", name="Continue")).to_be_disabled()
    pick(page, "maths")
    expect(page.locator('.wcard[data-key="maths"]')).to_have_attribute("aria-pressed", "true")
    press_continue(page)
    expect(page.get_by_role("heading", name="Which chapter?")).to_be_visible()
    expect(page.locator(".wcard--chapter")).to_have_count(24)
    expect(page.locator(".wcard--soon")).to_have_count(23)
    expect(page.get_by_role("button", name="Continue")).to_be_disabled()
    # A chapter that is not written yet cannot be picked.
    page.locator('.wcard[data-key="integers"]').click(force=True)
    expect(page.get_by_role("button", name="Continue")).to_be_disabled()
    pick(page, "squares-cubes-exponents")
    press_continue(page)
    expect(page.get_by_role("heading", name="What level would you like?")).to_be_visible()
    expect(page.get_by_role("button", name="Continue")).to_be_disabled()
    pick(page, "7")
    expect(page.get_by_role("button", name="Continue")).to_be_enabled()
    pick(page, "8")
    expect(page.locator('.wcard[data-key="7"]')).to_have_attribute("aria-pressed", "false")
    press_continue(page)
    expect(page).to_have_url(f"{base_url}/learn")
    expect(page.locator("#choice-chip")).to_contain_text("Squares, cubes and exponents · Grade 8")


def test_the_progress_bar_and_back_arrow_follow_the_steps(page: Page, base_url: str) -> None:
    page.goto(base_url)
    expect(page.locator(".wizard__back")).to_have_attribute("aria-hidden", "true")
    pick(page, "maths")
    press_continue(page)
    expect(page.locator(".wizard__seg > span").nth(0)).to_have_attribute("style", "width: 100%")
    page.get_by_role("button", name="Back").click()
    expect(page.get_by_role("heading", name="What do you want to learn?")).to_be_visible()


def test_back_goes_one_box_back_and_the_choice_is_remembered(page: Page, base_url: str) -> None:
    page.goto(base_url)
    pick(page, "maths")
    press_continue(page)
    pick(page, "squares-cubes-exponents")
    press_continue(page)
    page.get_by_role("button", name="Back").click()
    expect(page.get_by_role("heading", name="Which chapter?")).to_be_visible()
    page.get_by_role("button", name="Back").click()
    expect(page.get_by_role("heading", name="What do you want to learn?")).to_be_visible()
    pick(page, "maths")
    press_continue(page)
    pick(page, "squares-cubes-exponents")
    press_continue(page)
    pick(page, "8")
    press_continue(page)
    page.goto(base_url)
    expect(page.get_by_text("Pick up where you left off")).to_be_visible()
    page.get_by_role("link", name="Continue").click()
    expect(page).to_have_url(f"{base_url}/learn")
    page.get_by_role("link", name=re.compile("Change")).click()
    expect(page.get_by_role("heading", name="What do you want to learn?")).to_be_visible()


def test_home_works_by_keyboard_and_without_hover(page: Page, base_url: str) -> None:
    page.goto(base_url)
    page.locator('.wcard[data-key="maths"]').focus()
    page.keyboard.press("Enter")
    page.keyboard.press("Tab")
    page.get_by_role("button", name="Continue").focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("heading", name="Which chapter?")).to_be_focused()
    page.locator('.wcard[data-key="squares-cubes-exponents"]').focus()
    page.keyboard.press("Space")
    expect(page.locator('.wcard[data-key="squares-cubes-exponents"]')).to_have_attribute(
        "aria-pressed", "true"
    )
    heights = page.locator(".wcard").evaluate_all(
        "els => els.map(e => e.getBoundingClientRect().height)"
    )
    assert all(height >= 44 for height in heights)  # touch targets


def test_home_cards_fit_an_ipad_in_both_directions(
    playwright_instance: Playwright, base_url: str
) -> None:
    browser = playwright_instance.chromium.launch(channel="chrome")
    for width, height in ((768, 1024), (1024, 768)):
        context = browser.new_context(viewport={"width": width, "height": height})
        context.add_init_script("localStorage.setItem('slj.guest.v1', '1')")
        page = context.new_page()
        page.goto(base_url)
        pick(page, "maths")
        press_continue(page)
        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert overflow <= 0, (width, overflow)
        pick(page, "squares-cubes-exponents")
        press_continue(page)
        expect(page.get_by_role("heading", name="What level would you like?")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth - window.innerWidth") <= 0
    browser.close()


# ---- the two levels of a chapter ---------------------------------------------------------------
def choose_level(page: Page, base_url: str, grade: str) -> None:
    page.goto(base_url)
    pick(page, "maths")
    press_continue(page)
    pick(page, "squares-cubes-exponents")
    press_continue(page)
    pick(page, grade)
    press_continue(page)
    expect(page).to_have_url(f"{base_url}/learn")


def test_grade_7_opens_a_lighter_path_and_keeps_its_own_progress(page: Page, base_url: str) -> None:
    choose_level(page, base_url, "7")
    expect(page.locator("#choice-chip")).to_contain_text("Grade 7")
    expect(page.locator(".path-item")).to_have_count(4)
    expect(page.get_by_text("Exponents and powers")).to_be_visible()
    page.goto(f"{base_url}/practice?set=squares")
    prompt = page.locator(".item-prompt").inner_text().strip()
    page.get_by_label("Your answer").fill(answer_for(prompt)) if not answer_for(prompt).startswith(
        "choice:"
    ) else page.locator(f'input[value="{answer_for(prompt)[7:]}"]').check()
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()
    seven = page.evaluate(
        "JSON.parse(localStorage.getItem('slj.progress.v1.squares-cubes-exponents.7')).attempts.length"
    )
    assert seven == 1
    assert page.evaluate("localStorage.getItem('slj.progress.v1')") is None  # Grade 8 is untouched
    choose_level(page, base_url, "8")
    expect(page.locator(".path-item")).to_have_count(11)
    expect(page.locator("#choice-chip")).to_contain_text("Grade 8")


def test_grade_7_exponents_lesson_with_the_powers_lab(page: Page, base_url: str) -> None:
    choose_level(page, base_url, "7")
    page.goto(f"{base_url}/lesson/exponents")
    nxt = page.get_by_role("button", name="Next step")
    expect(nxt).to_be_disabled()
    page.get_by_role("button", name="More first power").click()
    expect(page.locator(".readout")).to_contain_text("2⁴ × 2² = (2 × 2 × 2 × 2) × (2 × 2) = 2⁶")
    nxt.click()
    page.locator('input[value="b"]').check()
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Why it works")).to_be_visible()
    nxt.click()
    expect(nxt).to_be_disabled()
    page.get_by_role("button", name="More second power").click()
    page.get_by_role("button", name="A power of a power").click()
    expect(page.locator(".readout")).to_contain_text("groups of 2")
    page.get_by_role("button", name="More groups").click()
    expect(nxt).to_be_enabled()
    nxt.click()
    expect(page.locator(".theory-block").first).to_be_visible()
    assert page.locator(".theory-block").count() >= 3
    expect(page.get_by_text("Multiplying powers with the same base")).to_be_visible()
    assert "negative" not in page.locator("#stage-panel").inner_text().lower()  # none at Grade 7
    nxt.click()
    page.get_by_label("Your answer").fill("7")
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Correct.")).to_be_visible()
    nxt.click()
    page.get_by_label("I mostly get it").check()
    page.get_by_role("button", name="Finish").click()
    expect(page.get_by_text("Lesson complete")).to_be_visible()


def test_grade_7_cubes_only_builds_cubes(page: Page, base_url: str) -> None:
    choose_level(page, base_url, "7")
    page.goto(f"{base_url}/lesson/cubes")
    expect(page.get_by_role("button", name="Group in threes")).to_have_count(0)
    page.get_by_role("button", name="Make the cube one bigger").click()
    expect(page.get_by_role("button", name="Next step")).to_be_enabled()


# ---- a picture beside the tutor's explanation ---------------------------------------------------
def ask_tutor(page: Page, text: str) -> None:
    page.get_by_label("Ask your tutor").fill(text)
    page.get_by_role("button", name="Send").click()


def test_a_doubt_in_a_lesson_gets_a_picture_with_steps_beside_the_reply(
    page: Page, base_url: str
) -> None:
    page.goto(f"{base_url}/lesson/squares")
    ask_tutor(page, "why is 7² not 14")
    card = page.locator(".tutor-visual")
    expect(card).to_be_visible()
    expect(card.locator(".tv-title")).to_have_text("7² and 7 × 2 are different")
    expect(card.locator(".tv-step")).to_contain_text("7² is 7 rows with 7 tiles in each row")
    expect(card.get_by_role("button", name="Previous step")).to_be_disabled()
    card.get_by_role("button", name="Next step").click()
    expect(card.locator(".tv-step")).to_contain_text("7 × 2 is only 2 rows of 7 tiles")
    expect(card.locator(".tv-svg rect")).to_have_count(7 * 7 + 2 * 7)
    card.get_by_role("button", name="Next step").click()
    expect(card.get_by_role("button", name="Next step")).to_be_disabled()
    expect(card.locator(".tv-step")).to_contain_text("49 tiles")
    card.get_by_role("button", name="Close picture").click()
    expect(page.locator(".tutor-visual")).to_have_count(0)


def test_an_old_picture_never_stays_beside_a_new_reply(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson/squares")
    ask_tutor(page, "what happens when we add 2² and 3²")
    expect(page.locator(".tutor-visual .tv-title")).to_have_text("Adding 2² and 3²")
    ask_tutor(page, "What is 7²?")
    expect(page.locator(".tutor-visual")).to_have_count(1)
    expect(page.locator(".tutor-visual .tv-title")).to_contain_text("7")
    expect(page.locator(".tutor-visual .tv-title")).not_to_contain_text("Adding")
    ask_tutor(page, "tell me a joke")  # a refusal carries no picture
    expect(page.locator(".tutor-log")).to_contain_text("only help")
    expect(page.locator(".tutor-visual")).to_have_count(0)


def test_the_picture_lights_up_the_part_the_sentence_is_about(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson/squares")
    ask_tutor(page, "how many new tiles when a 6 by 6 square grows to 7 by 7")
    card = page.locator(".tutor-visual")
    expect(card.locator(".tv-step")).to_contain_text("Start with a 6 × 6 square")
    expect(card.locator(".tv-svg .tv-dim")).to_have_count(0)
    card.get_by_role("button", name="Next step").click()
    expect(card.locator(".tv-step")).to_contain_text("new row of 6 tiles")
    expect(card.locator(".tv-svg .tv-dim")).to_have_count(36)  # the old square fades
    expect(card.locator(".tv-svg .tv-b:not(.tv-dim)")).to_have_count(6)  # the new row stands out


@pytest.mark.parametrize("screen", ["/lesson/squares", "/practice?set=squares"])
def test_a_vague_doubt_still_gets_a_picture(page: Page, base_url: str, screen: str) -> None:
    page.goto(f"{base_url}{screen}")
    ask_tutor(page, "I don't get it")
    expect(page.locator(".tutor-visual")).to_be_visible()
    expect(page.locator(".tutor-visual .tv-step")).not_to_be_empty()


def test_a_picture_for_an_open_practice_question_does_not_give_the_answer(
    page: Page, base_url: str
) -> None:
    page.goto(f"{base_url}/practice?set=squares")
    prompt = page.locator(".item-prompt").inner_text().strip()
    answer = answer_for(prompt)
    number = re.search(r"(\d+)²", prompt)
    assert number and not answer.startswith("choice:"), prompt  # a plain "What is n²?" question
    n = int(number.group(1))
    ask_tutor(page, f"why is {n}² not {2 * n}")
    card = page.locator(".tutor-visual")
    expect(card).to_be_visible()
    assert answer not in card.inner_text()  # the picture uses a different example while it is open
    expect(card).to_contain_text("does not give away your answer")


def test_different_doubts_get_different_pictures(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/lesson/squares")
    ask_tutor(page, "how many new tiles when a 6 by 6 square grows to 7 by 7")
    expect(page.locator(".tutor-visual .tv-title")).to_have_text("How a 6 × 6 square grows")
    ask_tutor(page, "what is the square root of 49")
    expect(page.locator(".tutor-visual .tv-title")).to_have_text("√49 = 7")
    expect(page.locator(".tutor-visual")).to_have_count(1)  # one picture at a time: the latest
    ask_tutor(page, "tell me a joke")
    expect(page.locator(".tutor-visual .tv-title")).to_have_text(
        "√49 = 7"
    )  # a refusal changes nothing


def test_grade_7_exponent_doubt_shows_the_factors(page: Page, base_url: str) -> None:
    choose_level(page, base_url, "7")
    page.goto(f"{base_url}/lesson/exponents")
    ask_tutor(page, "why is 2³ × 2² = 2⁵")
    card = page.locator(".tutor-visual")
    expect(card.locator(".tv-title")).to_have_text("2³ × 2²")
    expect(card.locator(".factor-dot")).to_have_count(3)
    card.get_by_role("button", name="Next step").click()
    expect(card.locator(".factor-dot")).to_have_count(5)
    card.get_by_role("button", name="Next step").click()
    expect(card.locator(".tv-step")).to_contain_text("3 + 2 = 5 factors")


def test_the_lessons_own_picture_follows_the_tutor_after_the_prediction(
    page: Page, base_url: str
) -> None:
    page.goto(f"{base_url}/lesson/squares")
    page.get_by_role("button", name="Make the side one longer").click()
    page.get_by_role("button", name="Next step").click()
    # Predicting: the model is covered, so the tutor leaves it alone.
    ask_tutor(page, "why is 9² not 18")
    expect(page.locator(".tutor-visual")).to_be_visible()
    expect(page.get_by_text("The picture on the left now shows")).to_have_count(0)
    page.locator('input[value="c"]').check()
    page.get_by_role("button", name="Check my answer").click()
    expect(page.get_by_text("Why it works")).to_be_visible()
    ask_tutor(page, "why is 9² not 18")
    expect(page.get_by_text("The picture on the left now shows the same example.")).to_be_visible()
    expect(page.locator(".readout")).to_contain_text("9 × 9 = 81")


# ---- worked examples and harder questions ------------------------------------------------------
def test_asking_for_a_worked_example_shows_it_step_by_step_with_pictures(
    page: Page, base_url: str
) -> None:
    page.goto(f"{base_url}/lesson/squares")
    ask_tutor(page, "show me a worked example")
    card = page.locator(".tutor-example")
    expect(card).to_be_visible()
    expect(card.locator(".tv-question")).to_contain_text("Question:")
    expect(card.get_by_text("Step 1 of")).to_be_visible()
    expect(card.get_by_role("button", name="Previous step")).to_be_disabled()
    seen_pictures = 0
    for _ in range(8):
        if card.locator(".tv-svg, .illus").count():
            seen_pictures += 1
        if card.get_by_role("button", name="Next step").is_disabled():
            break
        card.get_by_role("button", name="Next step").click()
    assert seen_pictures >= 1
    expect(card.get_by_text("That is the whole example")).to_be_visible()
    card.get_by_role("button", name="Close example").click()
    expect(page.locator(".tutor-example")).to_have_count(0)


def test_asking_for_a_harder_question_adds_one_and_keeps_the_current_one(
    page: Page, base_url: str
) -> None:
    page.goto(f"{base_url}/practice?set=squares")
    first = page.locator(".item-prompt").first.inner_text().strip()
    ask_tutor(page, "give me a harder question")
    challenge = page.locator(".challenge")
    expect(challenge).to_be_visible()
    expect(challenge.get_by_text("A harder question")).to_be_visible()
    harder = challenge.locator(".item-prompt").inner_text().strip()
    assert harder != first
    assert page.locator(".item-prompt").first.inner_text().strip() == first  # still in place
    answer = answer_for(harder) if harder in ITEM_BY_PROMPT else None
    if answer and not answer.startswith("choice:"):
        challenge.get_by_label("Your answer").fill(answer)
        challenge.get_by_role("button", name="Check my answer").click()
        expect(challenge.get_by_text("Correct.")).to_be_visible()
        attempts = page.evaluate("JSON.parse(localStorage.getItem('slj.progress.v1')).attempts")
        assert any(a["item_id"] == ITEM_BY_PROMPT[harder]["id"] and a["correct"] for a in attempts)
    ask_tutor(page, "another harder one")
    expect(page.locator(".challenge")).to_have_count(2)  # a new one, never the same question twice
    prompts = page.locator(".challenge .item-prompt").all_inner_texts()
    assert len(set(prompts)) == 2
