import copy
import json
from typing import Any

import pytest
from pydantic import ValidationError

from app.features.curriculum.loader import SQUARE_NUMBERS_FILE, get_square_numbers
from app.features.curriculum.models import LOOP_STAGES, ContentPack


def raw() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(SQUARE_NUMBERS_FILE.read_text(encoding="utf-8"))
    return copy.deepcopy(data)


def test_sample_content_loads_and_has_the_full_learning_loop() -> None:
    concept = get_square_numbers().concept
    assert tuple(s.id for s in concept.stages) == LOOP_STAGES
    assert concept.author_status == "draft"  # not yet teacher-reviewed
    assert sum(1 for i in concept.items if i.role == "practice") >= 4


def test_every_item_has_staged_hints_and_hints_do_not_state_the_answer() -> None:
    for item in get_square_numbers().concept.items:
        assert len(item.hints) >= 2
        for hint in item.hints:
            assert not any(v in hint.split() for v in item.protected_values())


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda d: d["concept"].pop("mental_model"), "mental_model"),
        (lambda d: d["concept"].update(objectives=["only one"]), "objectives"),
        (lambda d: d["concept"].update(prerequisites=[]), "prerequisites"),
        (lambda d: d["concept"].update(misconceptions=[]), "misconceptions"),
        (lambda d: d["concept"].update(stages=d["concept"]["stages"][:-1]), "stages must follow"),
        (lambda d: d["concept"]["items"][2].update(hints=["only one hint"]), "hints"),
        (lambda d: d["concept"]["items"][2].pop("answer"), "needs an answer"),
        (lambda d: d["concept"]["items"][1].update(role="practice"), "exactly one"),
        (
            lambda d: d["concept"]["items"][2]["misconceptions"][0].update(tag="unknown_tag"),
            "undeclared misconceptions",
        ),
        (
            lambda d: d["concept"]["items"][2].update(hints=["It is 49.", "Try 7 times 7"]),
            "final answer",
        ),
        (lambda d: d["concept"]["items"][3].update(correct_option="z"), "correct_option"),
    ],
)
def test_incomplete_or_inconsistent_content_is_rejected(mutate: Any, message: str) -> None:
    data = raw()
    mutate(data)
    with pytest.raises(ValidationError) as error:
        ContentPack.model_validate(data)
    assert message in str(error.value)
