"""The Claude adapter, tested with a stand-in for the Anthropic client (no key, no network)."""

import json
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2 as httpx
import pytest
from pydantic import SecretStr

from app.config import Settings
from app.features.curriculum.loader import get_square_numbers
from app.features.tutor.claude import ClaudeAdapter
from app.features.tutor.port import Intent, TutorContext, TutorUnavailable
from app.features.tutor.service import answer_question, build_adapter

G8 = get_square_numbers().concept


def ctx() -> TutorContext:
    return TutorContext(
        topic=G8.title, objective=G8.objectives[0], mental_model=G8.mental_model, screen="lesson",
        stage=None, item=None, hints_used=0, answer_allowed=False, current_n=None,
        visual_kinds=frozenset({"add_squares", "square_vs_double"}),
    )  # fmt: skip


def response(payload: object, stop: str = "end_turn") -> Any:
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text=text)])


class FakeMessages:
    def __init__(self, outcomes: list[Any]) -> None:
        self.outcomes = outcomes
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def adapter_with(outcomes: list[Any]) -> tuple[ClaudeAdapter, FakeMessages]:
    settings = Settings(_env_file=None, anthropic_api_key=SecretStr("test-key"))
    adapter = ClaudeAdapter(settings)
    fake = FakeMessages(outcomes)
    adapter._client = SimpleNamespace(messages=fake)  # type: ignore[assignment]
    return adapter, fake


def api_error(cls: type[anthropic.APIStatusError], status: int) -> anthropic.APIStatusError:
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls("busy", response=httpx.Response(status, request=request), body=None)


def test_settings_pick_sonnet_5_5_and_read_the_key_from_the_environment() -> None:
    settings = Settings(_env_file=None, tutor_provider="claude", anthropic_api_key=SecretStr("k"))
    assert settings.anthropic_model == "claude-sonnet-5-5" and settings.claude_key_configured
    assert isinstance(build_adapter(settings), ClaudeAdapter)
    assert not Settings(_env_file=None).claude_key_configured


def test_without_a_key_the_tutor_rests_instead_of_crashing() -> None:
    adapter = ClaudeAdapter(Settings(_env_file=None))
    out = answer_question("give me a hint", ctx(), adapter)
    assert out.degraded and out.mode == "ai"


def test_a_reply_and_its_picture_come_from_the_structured_json() -> None:
    visual = {"kind": "add_squares", "n": None, "base": None, "m": None, "k": None, "a": 3, "b": 3}
    adapter, fake = adapter_with([response({"in_scope": True, "reply": " Hi. ", "visual": visual})])
    reply = adapter.reply("add two squares", Intent(), ctx())
    assert reply.text == "Hi." and reply.in_scope
    assert reply.visual == {"kind": "add_squares", "a": 3, "b": 3}  # empty fields are dropped
    sent = fake.calls[0]
    assert sent["model"] == "claude-sonnet-5-5"
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert "temperature" not in sent and "thinking" not in sent  # not accepted by this model


def test_a_busy_model_falls_back_once_then_gives_up_gracefully() -> None:
    ok = response({"in_scope": True})
    adapter, fake = adapter_with([api_error(anthropic.InternalServerError, 529), ok])
    assert adapter.in_scope("hello", ctx()) is True
    assert [c["model"] for c in fake.calls] == ["claude-sonnet-5-5", "claude-sonnet-5"]
    adapter, _ = adapter_with([api_error(anthropic.RateLimitError, 429)] * 2)
    with pytest.raises(TutorUnavailable):
        adapter.in_scope("hello", ctx())


def test_a_bad_key_or_request_does_not_retry() -> None:
    adapter, fake = adapter_with([api_error(anthropic.AuthenticationError, 401)])
    with pytest.raises(TutorUnavailable):
        adapter.in_scope("hello", ctx())
    assert len(fake.calls) == 1


@pytest.mark.parametrize("bad", [response("not json"), response({"in_scope": True}, "refusal")])
def test_unreadable_or_refused_replies_become_the_resting_state(bad: Any) -> None:
    adapter, _ = adapter_with([bad])
    with pytest.raises(TutorUnavailable):
        adapter.in_scope("hello", ctx())


def test_the_approach_check_validates_the_verdict() -> None:
    adapter, _ = adapter_with([response({"verdict": "sound", "response": "Nice plan."})])
    feedback = adapter.evaluate_approach("I will add them", ctx())
    assert feedback and feedback.verdict == "sound"
    adapter, _ = adapter_with([response({"verdict": "great", "response": "x"})])
    with pytest.raises(TutorUnavailable):
        adapter.evaluate_approach("plan", ctx())
