"""The tutor's memory of THIS session: every problem, worked example, board, picture and answer it showed, each with
a short name, so the child can refer back to it later ("that example", "the carpet problem", "the one with three
negatives", "why was the second step 5?", "you said squares can't end in 7, why?").

It also understands step references on a board, and quotes back what the guide said. Nothing here is sent anywhere.

Ported from Quest Companion v68.3 (backend/app/memory.py).
"""

from __future__ import annotations

import copy
import re
from typing import Any

ORD = {
    "first": 1,
    "1st": 1,
    "second": 2,
    "2nd": 2,
    "third": 3,
    "3rd": 3,
    "fourth": 4,
    "4th": 4,
    "fifth": 5,
    "5th": 5,
    "sixth": 6,
    "6th": 6,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
}
KIND_WORDS = {
    "example": "example",
    "examples": "example",
    "problem": "problem",
    "question": "problem",
    "puzzle": "problem",
    "board": "board",
    "explanation": "board",
    "picture": "picture",
    "drawing": "picture",
    "diagram": "picture",
    "list": "board",
    "theory": "board",
    "video": "video",
    "animation": "video",
    "quiz": "check",
    "check": "check",
}
STOP = set(
    """a an the this that these those it its is are was were be to of in on at for and or with about me my you your i we
    can could would please pls show tell explain again go back open see what why how did do does one ones which where earlier
    before previous last time said told showed gave there here then so just like same""".split()
)

# a reference to something from earlier (not "this problem", which is on screen)
REF = re.compile(
    r"\b(that|the other|the old|the earlier|the previous|your|the last) (example|one|problem|puzzle|picture|board|question|explanation|sum|list|drawing)\b"
    r"|\b(earlier|before|a while ago|last time|previously)\b"
    r"|\byou (said|told|showed|gave|explained|mentioned|drew)\b"
    r"|\b(go back to|back to|show me again|show again|once more|see again|open) the (?!problem\b)(\w+ )?(example|one|problem|puzzle|picture|board|list|\w+ problem)\b"
    r"|\bthe one (with|about|where|that)\b"
    r"|\b(show|open|see|bring)\b.{0,40}\bagain\b"
    r"|\bthe (example|problem|puzzle|picture|board|list|drawing) (with|about|where|that had)\b"
    r"|\b(first|second|third|fourth|fifth|sixth|1st|2nd|3rd|4th|5th|6th|last|previous) (step|line|example|problem|board|picture|puzzle)\b"
    r"|\b(step|line) (\d+)\b",
    re.I,
)
STEP = re.compile(
    r"\b(first|second|third|fourth|fifth|sixth|1st|2nd|3rd|4th|5th|6th|last)\s+(step|line)\b|\b(step|line)\s+(\d+)\b",
    re.I,
)
SAID = re.compile(r"\byou (said|told|mentioned|explained)\b|\bwhat did you (say|tell)\b", re.I)


def words(text: str) -> set[str]:
    t = re.sub(r"\*+|[`#>]", " ", str(text or "")).lower().replace("−", "-")
    out = {w for w in re.findall(r"[a-z]{3,}", t) if w not in STOP}
    out |= {w.rstrip("s") for w in out}
    return out


def nums(text: str) -> set[str]:
    return set(re.findall(r"-?\d+(?:\.\d+)?", str(text or "").replace("−", "-")))


class Memory:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []
        self.turn = 0

    def record(
        self, asked: str, out: dict[str, Any], snapshot: dict[str, Any] | None = None
    ) -> None:
        """Remember what this turn showed: a problem, a board (example / explanation / list), a picture, or just words."""
        self.turn += 1
        if not isinstance(out, dict):
            return
        L = (
            out.get("lesson")
            if isinstance(out.get("lesson"), dict)
            else out
            if out.get("stage")
            else None
        )
        say = str((out.get("chat") or {}).get("say") or (L or {}).get("say") or "")
        if L:
            stage = L.get("stage", "")
            board = (L.get("board") or {}).get("lines") or []
            prob = L.get("problem") or {}
            if stage == "intro" and not board:
                kind, title = (
                    "problem",
                    f"{prob.get('story', '')} {prob.get('question', '')}".strip(),
                )
            elif board:
                kind, title = (
                    (
                        "example"
                        if stage in ("example", "explain", "show") or L.get("example")
                        else "board"
                    ),
                    re.sub(r"\*+", "", str(board[0])),
                )
            elif stage == "video":
                kind, title = "video", " ".join((L.get("video") or {}).get("captions", [])[:2])
            elif L.get("canvas"):
                kind, title = "picture", str((L.get("canvas") or {}).get("title", "a picture"))
            else:
                kind, title = "answer", say[:120]
            blob = " ".join(
                [
                    title,
                    say,
                    " ".join(map(str, board)),
                    asked,
                    str(prob.get("story", "")),
                    str(prob.get("question", "")),
                ]
            )
            self._add(
                kind,
                title,
                blob,
                asked,
                say,
                lesson=copy.deepcopy(L),
                lines=[str(x) for x in board],
                snapshot=snapshot if kind == "problem" else None,
            )
        elif say:
            self._add("said", say[:120], f"{asked} {say}", asked, say)

    def _add(self, kind: str, title: str, blob: str, asked: str, say: str, **extra: Any) -> None:
        self.items.append(
            {
                "kind": kind,
                "title": title[:160],
                "words": words(blob),
                "nums": nums(blob),
                "asked": asked,
                "say": say,
                "turn": self.turn,
                **extra,
            }
        )
        self.items = self.items[-60:]

    def find(self, text: str, current_title: str = "") -> dict[str, Any] | None:
        """The thing the child means. Ordinals ('the second example') count from the start; 'that / the last / previous'
        means the latest one; otherwise the best match by the words and numbers they used."""
        low = text.lower()
        want_kind = next(
            (KIND_WORDS[w] for w in re.findall(r"[a-z]+", low) if w in KIND_WORDS), None
        )
        pool = [
            x for x in self.items if x["kind"] != "said"
        ]  # (this turn is recorded only after it's answered)
        if not pool:
            return None
        if want_kind:
            same = [
                x
                for x in pool
                if x["kind"] == want_kind
                or (want_kind == "example" and x["kind"] == "board")
                or (want_kind == "board" and x["kind"] == "example")
            ]
            pool = same or pool
        m = re.search(
            r"\b(first|second|third|fourth|fifth|sixth|1st|2nd|3rd|4th|5th|6th)\s+(example|problem|board|picture|puzzle|one)\b",
            low,
        )
        if m and not STEP.search(low[m.start() : m.end()]):
            k = ORD[m.group(1)]
            return pool[k - 1] if 0 < k <= len(pool) else None
        w, n = words(text) - set(KIND_WORDS), nums(text)
        best, score = None, 0.0
        for i, x in enumerate(pool):
            s = (
                2.0 * len(w & x["words"]) + 3.0 * len(n & x["nums"]) + 0.01 * i
            )  # later items win ties
            if x["title"] and x["title"] == current_title:
                s -= 1.5  # not the thing already on screen
            if s > score:
                best, score = x, s
        if best and score >= 2.0:
            return best
        if w and best is None or (w and score < 2.0 and len(w) >= 2):
            return None  # they named things (zebra, volcano) that nothing earlier had
        if re.search(r"\b(that|the last|the previous|previous|earlier)\b", low):
            return pool[-1]
        return None

    def said_about(self, text: str) -> dict[str, Any] | None:
        """'You said squares can't end in 7': the guide's own earlier words that match best."""
        w, n = words(text) - {"said", "told", "mentioned", "explained", "say", "tell"}, nums(text)
        best, score = None, 0.0
        for i, x in enumerate(self.items):
            s = 2.0 * len(w & words(x["say"])) + 3.0 * len(n & nums(x["say"])) + 0.01 * i
            if s > score:
                best, score = x, s
        return best if score >= 2.0 else None

    def board_for_step(self, text: str) -> dict[str, Any] | None:
        """The board a step question is about: the one named, else the latest board."""
        named = self.find(re.sub(r"\b(step|line)\s+\d+\b|\b\w+\s+(step|line)\b", " ", text))
        if named and named.get("lines"):
            return named
        return next((x for x in reversed(self.items) if x.get("lines")), None)


def step_index(text: str, n_lines: int) -> int | None:
    m = STEP.search(text)
    if not m:
        return None
    if m.group(1):
        w = m.group(1).lower()
        return n_lines - 1 if w == "last" else ORD.get(w, 1) - 1
    return int(m.group(4)) - 1
