"""Personal details are masked in typed text before it is stored or sent to a model."""

from pathlib import Path
from typing import Any, Literal

import pytest
from fastapi.testclient import TestClient

from app.api import get_adapter
from app.api_identity import get_service
from app.features.engine.safety import mask_pii
from app.features.identity.service import IdentityService, LoginLimiter
from app.features.tutor.port import (
    AdapterReply,
    ApproachFeedback,
    Intent,
    TutorContext,
)
from app.main import app

EMAIL = "riya.k@example.com"


class RecordingAdapter:
    """Implements TutorPort and keeps everything it was given."""

    mode: Literal["demo", "ai"] = "demo"

    def __init__(self) -> None:
        self.messages: list[str] = []
        self.contexts: list[TutorContext] = []

    def reply(self, message: str, intent: Intent, ctx: TutorContext) -> AdapterReply:
        self._record(message, ctx)
        return AdapterReply("What do you notice about the sides of the square?")

    def in_scope(self, message: str, ctx: TutorContext) -> bool:
        self._record(message, ctx)
        return True

    def evaluate_approach(self, text: str, ctx: TutorContext) -> ApproachFeedback | None:
        self._record(text, ctx)
        return ApproachFeedback("partial", "A good start. What would you do next?")

    def _record(self, message: str, ctx: TutorContext) -> None:
        self.messages.append(message)
        self.contexts.append(ctx)


@pytest.fixture
def adapter() -> Any:
    recording = RecordingAdapter()
    app.dependency_overrides[get_adapter] = lambda: recording
    yield recording
    app.dependency_overrides.pop(get_adapter, None)


@pytest.fixture
def client() -> Any:
    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (f"write to {EMAIL} please", "write to [email] please"),
        ("98765 43210", "[phone]"),
        ("9876543210", "[phone]"),
        ("+91 98765 43210", "[phone]"),
        ("+91-9876543210", "[phone]"),
        ("987 654 3210", "[phone]"),
        ("9876 543 210", "[phone]"),
        ("call 98765 43210 now", "call [phone] now"),
        ("+1 415 555 2671", "[phone]"),
        ("my number is 09876543210", "my number is [phone]"),
        ("call 9876543210.", "call [phone]."),
        ("No.9876543210", "No.[phone]"),
        ("my school is St Mary's High", "[school/address]"),
    ],
)
def test_personal_details_are_masked(text: str, expected: str) -> None:
    assert mask_pii(text) == (expected, True)


@pytest.mark.parametrize(
    "text",
    [
        "what is 12 squared",
        "is 1,00,000 a square number",
        "why is (-3) × (-2) = 6",
        "144 tiles in 12 rows",
        "1 4 9 16 25 36 49 64",
        "100 121 144 169 196 225",
        "1 3 5 7 9 11 13 15 17 19",
        "12 × 12 = 144 and 13 × 13 = 169",
        "is 1,00,00,000 a square number",
        "3.1415926535",
        "what is 1234 + 5678",
        "2025 2026 2027",
    ],
)
def test_ordinary_maths_is_unchanged(text: str) -> None:
    assert mask_pii(text) == (text, False)


def test_a_bare_long_number_is_taken_for_a_phone_number() -> None:
    """Known limit, accepted: a bare number of 10 to 13 digits is masked as a phone number."""
    assert mask_pii("is 10000000000 a perfect square") == ("is [phone] a perfect square", True)


def _ask(client: TestClient, message: str, **extra: Any) -> dict[str, Any]:
    payload = {"message": message, "screen": "practice", "item_id": "sq-p3", **extra}
    response = client.post("/api/tutor", json=payload)
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def test_the_tutor_never_sees_an_email(client: TestClient, adapter: RecordingAdapter) -> None:
    history = [{"role": "learner", "text": f"I am {EMAIL}"}]
    body = _ask(client, f"how do I square a number? mail {EMAIL}", history=history)
    assert body["masked"] is True
    assert adapter.messages and all("[email]" in m and EMAIL not in m for m in adapter.messages)
    assert [t.text for t in adapter.contexts[-1].history] == ["I am [email]"]
    assert EMAIL not in repr(adapter.contexts)


def test_an_ordinary_message_is_not_marked_as_masked(client: TestClient) -> None:
    assert _ask(client, "how do I square a number?")["masked"] is False


def test_a_served_example_also_says_whether_it_masked(client: TestClient) -> None:
    assert _ask(client, f"show me a worked example, {EMAIL}")["masked"] is True
    assert _ask(client, "show me a worked example")["masked"] is False


def test_a_typed_approach_is_masked(client: TestClient, adapter: RecordingAdapter) -> None:
    payload = {"item_id": "sq-p3", "text": f"multiply 12 by 12, {EMAIL}"}
    body = client.post("/api/practice/approach", json=payload).json()
    assert body["masked"] is True
    assert adapter.messages == ["multiply 12 by 12, [email]"]
    plain = client.post(
        "/api/practice/approach", json={"item_id": "sq-p3", "text": "multiply 12 by 12"}
    ).json()
    assert plain["masked"] is False
    assert adapter.messages[-1] == "multiply 12 by 12"


@pytest.fixture
def service(tmp_path: Path) -> IdentityService:
    return IdentityService(str(tmp_path / "demo.sqlite3"), LoginLimiter())


def test_a_day_plan_note_is_stored_masked(service: IdentityService) -> None:
    user, _, _ = service.signup("Riya", "1234")
    service.add_plan(user, "doubt", "little", 20, "roots, call 98765 43210")
    assert service.me(user)["last_plan"]["notes"] == "roots, call [phone]"


def test_a_day_plan_note_is_masked_through_the_api_and_on_restore(
    client: TestClient, service: IdentityService
) -> None:
    app.dependency_overrides[get_service] = lambda: service
    try:
        created = client.post("/api/auth/signup", json={"nickname": "Riya", "pin": "1234"}).json()
        plan = {"goal": "doubt", "confidence": "little", "minutes": 20, "notes": "98765 43210"}
        assert client.post("/api/me/plans", json=plan).status_code == 201
        assert client.get("/api/me").json()["last_plan"]["notes"] == "[phone]"
        # A browser backup still holds what was typed: it is masked when it comes back.
        Path(service.db_path).unlink()
        client.cookies.clear()
        backup = {**created["backup"], "last_plan": plan}
        body = {"nickname": "Riya", "pin": "1234", "backup": backup}
        assert client.post("/api/auth/restore", json=body).status_code == 201
        assert client.get("/api/me").json()["last_plan"]["notes"] == "[phone]"
    finally:
        app.dependency_overrides.pop(get_service, None)


def test_a_synced_explanation_is_stored_masked_and_answers_are_left_alone(
    service: IdentityService,
) -> None:
    user, _, _ = service.signup("Riya", "1234")
    data = {
        "attempts": [{"response": "10000000000"}],
        "lessons": {"squares": {"explanation": f"sides multiply. {EMAIL}", "reflection": None}},
    }
    kept = service.put_progress(user, "squares", "8", data, "2026-12-31T10:00:00Z")["data"]
    assert kept["lessons"]["squares"] == {"explanation": "sides multiply. [email]",
                                          "reflection": None}  # fmt: skip
    assert kept["attempts"] == data["attempts"]
