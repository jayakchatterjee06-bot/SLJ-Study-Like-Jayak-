"""Which chapter and grade level the learner is working in.

The home page saves the choice in a cookie ("chapter:grade"). Each request reads it, and the
rest of the app asks `current_pack()` for the content to use. With no cookie, or one that does
not name a level that is ready, the first chapter at Grade 8 is used.
"""

from contextvars import ContextVar

from app.features.curriculum.loader import get_pack, get_square_numbers
from app.features.curriculum.models import ContentPack

DEFAULT_CHOICE = ("squares-cubes-exponents", "8")
_selected: ContextVar[tuple[str, str]] = ContextVar("slj_selected", default=DEFAULT_CHOICE)


def parse_choice(value: str | None) -> tuple[str, str] | None:
    if not value or value.count(":") != 1:
        return None
    chapter, grade = value.split(":")
    return (chapter, grade) if get_pack(chapter, grade) is not None else None


def select_from_cookie(value: str | None) -> tuple[str, str]:
    choice = parse_choice(value) or DEFAULT_CHOICE
    _selected.set(choice)
    return choice


def current_choice() -> tuple[str, str]:
    return _selected.get()


def current_pack() -> ContentPack:
    return get_pack(*_selected.get()) or get_square_numbers()
