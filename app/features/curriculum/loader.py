"""Loads and validates versioned content from the content/ folder."""

import json
from functools import lru_cache
from pathlib import Path

from app.features.curriculum.models import ContentPack

CONTENT_DIR = Path(__file__).resolve().parents[3] / "content"
SQUARE_NUMBERS_FILE = CONTENT_DIR / "cbse" / "class8" / "square-numbers.json"


def load_pack(path: Path) -> ContentPack:
    return ContentPack.model_validate(json.loads(path.read_text(encoding="utf-8")))


@lru_cache
def get_square_numbers() -> ContentPack:
    return load_pack(SQUARE_NUMBERS_FILE)


@lru_cache
def get_pack(chapter_id: str, grade: str) -> ContentPack | None:
    """The content for one chapter at one grade level, or None if it is not written yet."""
    from app.features.curriculum.catalog import get_catalog

    chapter = next((c for c in get_catalog().chapters if c.id == chapter_id), None)
    path = chapter.content.get(grade) if chapter else None  # type: ignore[call-overload]
    return load_pack(CONTENT_DIR / path) if path else None
