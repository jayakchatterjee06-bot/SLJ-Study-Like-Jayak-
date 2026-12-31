"""Reads the engine's YAML content files (content/engine/). The only place that imports yaml."""

from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

# content/engine/ at the repository root: stories.yaml and math/ (pack, concepts, faq, journeys).
CONTENT_DIR = Path(__file__).resolve().parents[3] / "content" / "engine"


def load(path: Path) -> Any:
    """The parsed content of one YAML file."""
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)
