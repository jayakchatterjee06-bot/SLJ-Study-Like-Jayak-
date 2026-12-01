"""Pick the authored notes that best match a learner's question.

A specific phrase ("negative exponent") outweighs a general word ("negative"), symbol patterns
(such as 2^-3) count like a phrase, and notes from the lesson being studied get a small boost.
"""

import re

from app.features.curriculum.models import Note

LESSON_BONUS = 3


def _norm(text: str) -> str:
    return text.lower().replace("\u2212", "-").replace("\u00d7", "x").replace("\u2019", "'")


def _keyword_weight(keyword: str) -> int:
    words = len(keyword.split())
    return min(words * words, 9) if words > 1 else 1  # long phrases must not swamp the rest


def _matches(keyword: str, text: str) -> bool:
    key = _norm(keyword)
    if re.fullmatch(r"[a-z' ]+", key):  # plain words: match whole words only
        return re.search(rf"(?<![a-z]){re.escape(key)}(?![a-z])", text) is not None
    return key in text


def score(note: Note, message: str, lesson_id: str | None = None) -> int:
    text = _norm(message)
    total = sum(_keyword_weight(k) for k in note.keywords if _matches(k, text))
    total += sum(4 for pattern in note.patterns if re.search(pattern, text))
    if total and lesson_id and lesson_id in note.lessons:
        total += LESSON_BONUS
    return total


def select_notes(
    message: str, notes: list[Note], lesson_id: str | None = None, limit: int = 2
) -> tuple[Note, ...]:
    scored = [(score(note, message, lesson_id), index, note) for index, note in enumerate(notes)]
    ranked = sorted((s for s in scored if s[0] > 0), key=lambda s: (-s[0], s[1]))
    if not ranked:
        return ()
    best = ranked[0][0]
    # A second note is only offered if it is nearly as good a match as the first.
    return tuple(note for value, _, note in ranked[:limit] if value * 2 >= best)
