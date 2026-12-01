"""One recorded answer to a question, as saved on the learner's device."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Attempt:
    session_id: str
    item_id: str
    correct: bool
    attempt_no: int
    hints_used: int
    misconception_tags: tuple[str, ...]
    ts: str
    source: str = "practice"
    group: str = ""
    time_ms: int = 0
    approach: str = ""  # a thinking-prompt choice: an option id, "typed", "skipped" or ""
