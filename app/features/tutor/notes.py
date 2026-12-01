"""Pick the authored notes that match a learner's question."""

from app.features.curriculum.models import Note


def _norm(text: str) -> str:
    return text.lower().replace("\u2212", "-").replace("\u00d7", "x")


def select_notes(message: str, notes: list[Note], limit: int = 2) -> tuple[Note, ...]:
    text = _norm(message)
    scored = []
    for note in notes:
        score = sum(1 for keyword in note.keywords if _norm(keyword) in text)
        if score:
            scored.append((score, note))
    scored.sort(key=lambda pair: -pair[0])
    return tuple(note for _, note in scored[:limit])
