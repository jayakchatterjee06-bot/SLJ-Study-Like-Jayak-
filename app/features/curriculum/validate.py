"""Validate content files: python -m app.features.curriculum.validate [path ...]"""

import sys
from pathlib import Path

from pydantic import ValidationError

from app.features.curriculum.loader import CONTENT_DIR, load_pack


def main(argv: list[str]) -> int:
    paths = [Path(a) for a in argv] or sorted(
        p for p in CONTENT_DIR.rglob("*.json") if p.name != "catalog.json"
    )
    failed = False
    for path in paths:
        try:
            pack = load_pack(path)
        except (ValidationError, ValueError) as error:
            failed = True
            print(f"FAIL {path}\n{error}")
        else:
            concept = pack.concept
            print(f"ok   {path.name}: {concept.id} v{concept.version}, {len(concept.items)} items")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
