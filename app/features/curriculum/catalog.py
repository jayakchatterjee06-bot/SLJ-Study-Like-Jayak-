"""The chapter catalogue behind the home page: which chapters exist, which grade levels they
have, and which are ready to open. A chapter's content is written separately; this file only
says what is there."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

CATALOG_PATH = Path(__file__).resolve().parents[3] / "content" / "catalog.json"
GradeId = Literal["7", "8"]
Status = Literal["ready", "soon"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Subject(_Strict):
    id: str
    title: str
    summary: str
    ready: bool


class Grade(_Strict):
    id: GradeId
    title: str
    blurb: str


class Category(_Strict):
    id: str
    title: str


class CatalogChapter(_Strict):
    id: str
    title: str
    summary: str
    category: str
    icon: str
    kind: Literal["textbook", "extra"]
    books: list[GradeId] = Field(default_factory=list)  # which textbooks have this chapter
    levels: dict[GradeId, Status]
    # For each ready level, the content file (relative to content/) that teaches it.
    content: dict[GradeId, str] = Field(default_factory=dict)


class Catalog(_Strict):
    subjects: list[Subject]
    grades: list[Grade]
    categories: list[Category]
    chapters: list[CatalogChapter]

    @model_validator(mode="after")
    def _check(self) -> Self:
        ids = [c.id for c in self.chapters]
        if len(set(ids)) != len(ids):
            raise ValueError("chapter ids must be unique")
        known = {c.id for c in self.categories}
        grades = {g.id for g in self.grades}
        for chapter in self.chapters:
            if chapter.category not in known:
                raise ValueError(f"chapter {chapter.id!r}: unknown category")
            if set(chapter.levels) != grades:
                raise ValueError(f"chapter {chapter.id!r}: it needs a status for every grade")
            ready = {g for g, status in chapter.levels.items() if status == "ready"}
            if set(chapter.content) != ready:
                raise ValueError(f"chapter {chapter.id!r}: a ready level needs its content")
            for path in chapter.content.values():
                if not (CATALOG_PATH.parent / path).is_file():
                    raise ValueError(f"chapter {chapter.id!r}: content file {path!r} is missing")
            if (chapter.kind == "extra") != (not chapter.books):
                raise ValueError(f"chapter {chapter.id!r}: extra topics have no textbook")
        return self


@lru_cache
def get_catalog() -> Catalog:
    return Catalog.model_validate(json.loads(CATALOG_PATH.read_text(encoding="utf-8")))
