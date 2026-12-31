import random
import re
from pathlib import Path
from typing import Any

import pytest

from app.features.engine import content
from app.features.engine.concepts import SPECS
from app.features.engine.generator import fill
from app.features.engine.yaml_io import CONTENT_DIR, load

CONCEPT_IDS = sorted(p.stem for p in (CONTENT_DIR / "math" / "concepts").glob("*.yaml"))
ENGINE_KEYS = (
    "id",
    "title",
    "widget",
    "brief",
    "templates",
    "hints",
    "steps",
    "misconceptions",
    "think",
    "textbook",
    "video_rules",
    "explain",
)


def test_there_is_a_file_for_every_kind() -> None:
    assert set(CONCEPT_IDS) == set(SPECS)


@pytest.mark.parametrize("cid", CONCEPT_IDS)
def test_concept_loads_with_the_keys_the_engine_reads(cid: str) -> None:
    c = content.concept(cid)
    assert c["id"] == cid
    for key in ENGINE_KEYS:
        assert key in c, (cid, key)
    if c.get("parent"):
        assert c["topic_title"] == content.concept(c["parent"])["title"]


def test_concept_and_stories_are_cached() -> None:
    assert content.concept("sq_area") is content.concept("sq_area")
    assert content.stories() is content.stories()
    assert content.pack() is content.pack()


@pytest.mark.parametrize("cid", [c for c in CONCEPT_IDS if c != "ai_multi"])
def test_every_template_fills_in_every_world(cid: str) -> None:
    rng = random.Random(3)
    c = content.concept(cid)
    assert len(c["templates"]) >= 3, cid
    for world in content.stories().values():
        for t in c["templates"]:
            p = SPECS[cid].pick(2, rng)
            ctx = {
                **p,
                "place": world["place"],
                "where": world["where"],
                "people": world["people"],
                "item": world["items"][0][1],
                "nick": "Hero",
            }
            for text in (fill(t["story"], ctx), fill(t["question"], ctx)):
                assert not re.search(r"\{\w+\}", text), (cid, text)


def test_extra_templates_are_added_once() -> None:
    extra = load(CONTENT_DIR / "math" / "extra_templates.yaml")
    for cid, more in extra.items():
        templates = content.concept(cid)["templates"]
        for t in more:
            assert templates.count(t) == 1, cid


def test_class_info_picks_the_nearest_class_and_board() -> None:
    assert content.class_info(8)["grade"] == 8
    assert content.class_info(6)["grade"] == 7
    assert content.class_info(12)["grade"] == 9
    assert content.class_info(8, "ICSE")["refs"].startswith("ICSE")
    assert content.class_info(8, "State")["refs"] == content.class_info(8, "CBSE")["refs"]


@pytest.mark.parametrize(
    "text,kind,expected",
    [
        ("minus 3", "number", -3),
        ("it's −7 degrees", "number", -7),
        ("negative five", "number", -5),
        ("it is twelve", "number", 12),
        ("2,5", "number", 2),
        ("no idea", "number", None),
        ("(3, -2)", "point", (3, -2)),
        ("x is 4 and y is minus 1", "point", (4, -1)),
        ("just 4", "point", None),
    ],
)
def test_parse_answer(text: str, kind: str, expected: Any) -> None:
    assert content.parse_answer(text, kind) == expected


def _mixed_lists(o: Any, path: str, out: list[Any]) -> None:
    if isinstance(o, list):
        if any(isinstance(x, str) for x in o) and not all(isinstance(x, str) for x in o):
            out.append((path, [x for x in o if not isinstance(x, str)][:1]))
        for i, x in enumerate(o):
            _mixed_lists(x, f"{path}[{i}]", out)
    elif isinstance(o, dict):
        for k, v in o.items():
            _mixed_lists(v, f"{path}.{k}", out)


def test_every_text_list_in_the_content_is_all_text() -> None:
    """A line like `- Add on the number line: move right.` is read by YAML as data, not text."""
    bad: list[Any] = []
    files = sorted(Path(CONTENT_DIR).rglob("*.yaml"))
    assert files
    for f in files:
        _mixed_lists(load(f), f.name, bad)
    assert bad == [], f"quote these lines (a colon inside makes them a key: value pair): {bad[:5]}"


def test_plan_and_hint_lines_of_every_kind_are_text() -> None:
    bad: list[Any] = []
    for f in sorted((CONTENT_DIR / "math" / "concepts").glob("*.yaml")):
        c = load(f) or {}
        for key in ("plan", "hints", "steps", "real_life_lines"):
            v = c.get(key)
            if isinstance(v, list) and not all(isinstance(x, str) for x in v):
                bad.append((f.stem, key))
    assert bad == []
