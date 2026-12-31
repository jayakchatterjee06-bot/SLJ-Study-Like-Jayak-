"""The OpenAI and Groq adapter, tested with a stand-in transport (no key, no network)."""

import json
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.features.curriculum.loader import get_square_numbers
from app.features.tutor.openai_compatible import (
    ChatCompletionsAdapter,
    groq_adapter,
    openai_adapter,
)
from app.features.tutor.port import Intent, TutorContext, TutorUnavailable
from app.features.tutor.service import answer_question, build_adapter
from app.main import app

G8 = get_square_numbers().concept


def ctx() -> TutorContext:
    return TutorContext(
        topic=G8.title, objective=G8.objectives[0], mental_model=G8.mental_model, screen="lesson",
        stage=None, item=None, hints_used=0, answer_allowed=False, current_n=None,
        visual_kinds=frozenset({"add_squares", "square_vs_double"}),
    )  # fmt: skip


def answer(payload: object, finish: str = "stop", status: int = 200) -> httpx.Response:
    text = payload if isinstance(payload, str) else json.dumps(payload)
    choice = {"finish_reason": finish, "message": {"role": "assistant", "content": text}}
    return httpx.Response(status, json={"choices": [choice]})


class FakeProvider:
    """Answers each request with the next outcome and keeps what was sent."""

    def __init__(self, outcomes: list[httpx.Response | Exception]) -> None:
        self.outcomes = outcomes
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def bodies(self) -> list[dict[str, Any]]:
        return [json.loads(r.content) for r in self.requests]


def settings() -> Settings:
    return Settings(
        _env_file=None, openai_api_key=SecretStr("openai-key"), groq_api_key=SecretStr("groq-key")
    )


def openai_with(
    outcomes: list[httpx.Response | Exception],
) -> tuple[ChatCompletionsAdapter, FakeProvider]:
    fake = FakeProvider(outcomes)
    return openai_adapter(settings(), httpx.MockTransport(fake)), fake


def groq_with(
    outcomes: list[httpx.Response | Exception],
) -> tuple[ChatCompletionsAdapter, FakeProvider]:
    fake = FakeProvider(outcomes)
    return groq_adapter(settings(), httpx.MockTransport(fake)), fake


def test_settings_choose_the_provider_and_read_each_key_from_the_environment() -> None:
    chosen = Settings(_env_file=None, tutor_provider="openai", openai_api_key=SecretStr("k"))
    built = build_adapter(chosen)
    assert isinstance(built, ChatCompletionsAdapter) and built.provider == "openai"
    assert chosen.tutor_identity == ("openai", True, "gpt-5-mini")
    chosen = Settings(_env_file=None, tutor_provider="groq", groq_api_key=SecretStr("k"))
    built = build_adapter(chosen)
    assert isinstance(built, ChatCompletionsAdapter) and built.provider == "groq"
    assert chosen.tutor_identity == ("groq", True, "openai/gpt-oss-120b")
    empty = Settings(_env_file=None, openai_api_key=None, groq_api_key=None)
    assert not empty.openai_key_configured and not empty.groq_key_configured


@pytest.mark.parametrize("make", [openai_adapter, groq_adapter])
def test_without_a_key_the_tutor_rests_instead_of_crashing(make: Any) -> None:
    adapter = make(Settings(_env_file=None, openai_api_key=None, groq_api_key=None))
    out = answer_question("give me a hint", ctx(), adapter)
    assert out.degraded and out.mode == "ai"


def test_a_reply_and_its_picture_come_from_the_json() -> None:
    visual = {"kind": "add_squares", "n": None, "a": 3, "b": 3}
    adapter, fake = openai_with([answer({"in_scope": True, "reply": " Hi. ", "visual": visual})])
    reply = adapter.reply("add two squares", Intent(), ctx())
    assert reply.text == "Hi." and reply.in_scope
    assert reply.visual == {"kind": "add_squares", "a": 3, "b": 3}  # empty fields are dropped
    request, sent = fake.requests[0], fake.bodies()[0]
    assert str(request.url) == "https://api.openai.com/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer openai-key"
    assert sent["model"] == "gpt-5-mini" and sent["response_format"] == {"type": "json_object"}
    assert sent["reasoning_effort"] == "minimal"
    assert [m["role"] for m in sent["messages"]] == ["system", "user"]
    assert "JSON" in sent["messages"][0]["content"]  # JSON mode needs the word in the prompt


def test_a_reply_without_a_picture_is_fine_and_a_missing_field_is_not() -> None:
    adapter, _ = openai_with([answer({"in_scope": False, "reply": "Let's stay on squares."})])
    reply = adapter.reply("who won the match", Intent(), ctx())
    assert reply.visual is None and not reply.in_scope
    adapter, _ = openai_with([answer({"reply": "no scope field"})])
    with pytest.raises(TutorUnavailable):
        adapter.reply("hello", Intent(), ctx())


def test_groq_uses_its_own_address_key_and_models_and_no_reasoning_setting() -> None:
    adapter, fake = groq_with([answer({"in_scope": True})])
    assert adapter.in_scope("hello", ctx()) is True
    request, sent = fake.requests[0], fake.bodies()[0]
    assert str(request.url) == "https://api.groq.com/openai/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer groq-key"
    assert sent["model"] == "openai/gpt-oss-120b" and "reasoning_effort" not in sent


def test_a_busy_or_unknown_model_falls_back_once_then_gives_up_gracefully() -> None:
    adapter, fake = openai_with([httpx.Response(503), answer({"in_scope": True})])
    assert adapter.in_scope("hello", ctx()) is True
    assert [b["model"] for b in fake.bodies()] == ["gpt-5-mini", "gpt-4.1-mini"]
    assert "reasoning_effort" not in fake.bodies()[1]  # the fallback is not a reasoning model
    adapter, fake = groq_with([httpx.Response(404), answer({"in_scope": True})])
    assert adapter.in_scope("hello", ctx()) is True
    assert [b["model"] for b in fake.bodies()][1] == "llama-3.3-70b-versatile"
    adapter, _ = openai_with([httpx.Response(429), httpx.Response(429)])
    with pytest.raises(TutorUnavailable):
        adapter.in_scope("hello", ctx())


def test_an_unreachable_provider_becomes_the_resting_state() -> None:
    adapter, fake = openai_with([httpx.ConnectError("down"), httpx.ReadTimeout("slow")])
    out = answer_question("give me a hint", ctx(), adapter)
    assert out.degraded and len(fake.requests) == 2


@pytest.mark.parametrize("status", [400, 401, 403])
def test_a_bad_key_or_request_does_not_try_the_next_model(status: int) -> None:
    adapter, fake = openai_with([httpx.Response(status, text="no")])
    with pytest.raises(TutorUnavailable):
        adapter.in_scope("hello", ctx())
    assert len(fake.requests) == 1


def test_a_model_that_refuses_the_reasoning_setting_is_asked_again_without_it() -> None:
    refusal = httpx.Response(400, text="Unsupported parameter: 'reasoning_effort'")
    adapter, fake = openai_with([refusal, answer({"in_scope": True}), answer({"in_scope": True})])
    assert adapter.in_scope("hello", ctx()) is True
    first, second = fake.bodies()
    assert "reasoning_effort" in first and "reasoning_effort" not in second
    assert first["model"] == second["model"] == "gpt-5-mini"
    assert adapter.in_scope("again", ctx()) is True
    assert "reasoning_effort" not in fake.bodies()[2]  # remembered for later calls


@pytest.mark.parametrize(
    "bad",
    [
        answer("not json"),
        answer("[1, 2]"),
        answer({"in_scope": True}, "length"),
        answer({"in_scope": True}, "content_filter"),
        httpx.Response(200, json={"choices": []}),
        httpx.Response(200, json={"choices": [{"message": {"refusal": "no", "content": None}}]}),
    ],
)
def test_unreadable_cut_off_or_refused_replies_become_the_resting_state(bad: Any) -> None:
    adapter, _ = openai_with([bad])
    with pytest.raises(TutorUnavailable):
        adapter.in_scope("hello", ctx())


def test_the_approach_check_validates_the_verdict() -> None:
    adapter, _ = groq_with([answer({"verdict": "sound", "response": "Nice plan."})])
    feedback = adapter.evaluate_approach("I will add them", ctx())
    assert feedback and feedback.verdict == "sound"
    adapter, _ = groq_with([answer({"verdict": "great", "response": "x"})])
    with pytest.raises(TutorUnavailable):
        adapter.evaluate_approach("plan", ctx())


def test_code_checks_still_guard_a_reply_from_these_providers() -> None:
    wrong = answer({"in_scope": True, "reply": "Remember that 7 × 7 = 48."})
    adapter, _ = openai_with([wrong])
    out = answer_question("what is 7 squared?", ctx(), adapter)
    assert out.checks["post"] == "wrong_arithmetic" and "48" not in out.reply


def test_health_names_each_provider_without_leaking_a_key() -> None:
    body = TestClient(app).get("/health").json()
    assert {"claude_key_configured", "openai_key_configured", "groq_key_configured"} <= set(body)
    assert not any(key.endswith("api_key") for key in body)
