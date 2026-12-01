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
