"""The chapter catalogue behind the three-box home page."""

import copy
import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.features.curriculum.catalog import CATALOG_PATH, Catalog, get_catalog
from app.main import app

client = TestClient(app)
RAW = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def test_the_catalogue_lists_the_24_agreed_chapters() -> None:
    catalog = get_catalog()
    assert len(catalog.chapters) == 24
    extras = {c.id for c in catalog.chapters if c.kind == "extra"}
    assert extras == {"probability", "quadratic-equations", "linear-two-variables"}
    assert [g.id for g in catalog.grades] == ["7", "8"]
    assert [s.id for s in catalog.subjects] == ["maths", "physics", "chemistry", "biology"]
    assert [s.ready for s in catalog.subjects] == [True, False, False, False]


def test_every_chapter_comes_from_the_books_given_or_is_an_extra() -> None:
    for chapter in get_catalog().chapters:
        assert set(chapter.books) <= {"7", "8"}
        assert chapter.books or chapter.kind == "extra", chapter.id


def test_only_the_built_chapter_is_ready_and_it_points_at_its_content() -> None:
    ready = [(c.id, g) for c in get_catalog().chapters for g, s in c.levels.items() if s == "ready"]
    assert ready == [("squares-cubes-exponents", "7"), ("squares-cubes-exponents", "8")]
    built = next(c for c in get_catalog().chapters if c.id == "squares-cubes-exponents")
    assert built.content == {
        "7": "cbse/class7/squares-cubes-exponents.json",
        "8": "cbse/class8/square-numbers.json",
    }


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda d: d["chapters"].append(d["chapters"][0]), "unique"),
        (lambda d: d["chapters"][0].update(category="nope"), "unknown category"),
        (lambda d: d["chapters"][0]["levels"].pop("8"), "every grade"),
        (lambda d: d["chapters"][0]["levels"].update({"7": "ready"}), "needs its content"),
        (lambda d: d["chapters"][0].update(content={"7": "cbse/nope.json"}), "needs its content"),
        (lambda d: d["chapters"][0].update(kind="extra"), "no textbook"),
    ],
)
def test_a_broken_catalogue_is_rejected(mutate, message) -> None:  # type: ignore[no-untyped-def]
    data = copy.deepcopy(RAW)
    mutate(data)
    with pytest.raises(ValidationError) as error:
        Catalog.model_validate(data)
    assert message in str(error.value)


def test_the_catalog_endpoint_serves_the_home_page() -> None:
    body = client.get("/api/catalog").json()
    assert len(body["chapters"]) == 24 and body["grades"][1]["id"] == "8"
    assert {c["category"] for c in body["chapters"]} == {c["id"] for c in body["categories"]}


def test_every_icon_the_catalogue_names_exists() -> None:
    import re
    from pathlib import Path

    source = (
        Path(__file__).resolve().parents[1] / "app/web/static/js/chapter-icons.js"
    ).read_text()
    drawn = set(re.findall(r"^  (\w+): \[", source, re.MULTILINE))
    assert {c.icon for c in get_catalog().chapters} <= drawn
