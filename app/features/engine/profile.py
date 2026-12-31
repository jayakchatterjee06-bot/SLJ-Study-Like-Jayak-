"""Learner profile: turns what the child does in the discovery games into
preferences the lesson can use. See SPEC.md §3, §3A and §4.

Ported from Quest Companion v68.3 (backend/app/profile.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.features.engine import content

STORY_KEYS = [
    "movies",
    "cricket",
    "music",
    "space",
    "cooking",
    "gaming",
    "art",
    "animals",
    "football",
]

# Backpack items and world cards -> interest tags -> story setting.
ITEM_TAGS = {
    "bat": "cricket",
    "football": "sports",
    "guitar": "music",
    "headphones": "music",
    "paintbrush": "art",
    "sketchbook": "art",
    "camera": "movies",
    "controller": "gaming",
    "storybook": "reading",
    "telescope": "space",
    "pot": "cooking",
    "dance": "dance",
    "lego": "building",
    "puppy": "animals",
    "chess": "puzzles",
    "bicycle": "sports",
    "laptop": "coding",
    "plant": "nature",
    "popcorn": "movies",
    "rocket": "space",
}
TAG_TO_STORY = {
    "cricket": "cricket",
    "sports": "football",
    "football": "football",
    "music": "music",
    "dance": "music",
    "art": "art",
    "movies": "movies",
    "gaming": "gaming",
    "coding": "gaming",
    "building": "gaming",
    "puzzles": "gaming",
    "space": "space",
    "cooking": "cooking",
    "animals": "animals",
    "nature": "animals",
    "reading": "movies",
    "oceans": "animals",
    "machines": "space",
    "future": "space",
    "history": "movies",
}
TAG_LABEL = {
    "cricket": "cricket",
    "sports": "sport",
    "music": "music",
    "dance": "dancing",
    "art": "drawing and painting",
    "movies": "movies",
    "gaming": "video games",
    "coding": "coding",
    "building": "building things",
    "puzzles": "puzzles",
    "space": "space",
    "cooking": "cooking",
    "animals": "animals",
    "nature": "nature",
    "reading": "stories",
    "oceans": "oceans",
    "machines": "machines",
    "future": "the future",
    "history": "history",
}

# Hero scenarios: (item, choice) -> list of (trait, value 0..1).
SCENARIOS: dict[str, dict[str, list[tuple[str, float]]]] = {
    "sandcastle": {
        "rebuild": [("persistence", 0.8)],
        "redesign": [("persistence", 0.9), ("curiosity", 0.7)],
        "ask_crew": [("persistence", 0.6), ("social", 1.0)],
        "swim": [("persistence", 0.15)],
    },
    "door": {
        "open": [("curiosity", 0.95), ("challenge", 0.7)],
        "peek": [("curiosity", 0.65)],
        "walk_on": [("curiosity", 0.2), ("structure", 0.7)],
    },
    "chests": {
        "small_sure": [("challenge", 0.15)],
        "big_tricky": [("challenge", 0.95)],
    },
    "quiz": {
        "excited": [("test_worry", 0.05)],
        "fine": [("test_worry", 0.3)],
        "butterflies": [("test_worry", 0.7)],
        "hide": [("test_worry", 0.95)],
    },
    "map": {
        "trail": [("structure", 0.9)],
        "explore": [("structure", 0.15), ("curiosity", 0.7)],
    },
    "mistake": {
        "small_hint": [("feedback_hint", 1.0)],
        "show_me": [("feedback_show", 1.0)],
        "try_again": [("feedback_try", 1.0), ("persistence", 0.8)],
    },
}

TRAITS = [
    "persistence",
    "growth_mindset",
    "curiosity",
    "challenge",
    "test_worry",
    "structure",
    "math_enjoy",
    "math_value",
]

# The friends chat: each topic is a pair of opinions. value -1 = fully like Ria, +1 = fully like Kabir.
FRIENDS = {  # topic -> (trait, does Ria's side mean a HIGH score?)
    "mindset": ("growth_mindset", True),
    "enjoy": ("math_enjoy", True),
    "tests": ("test_worry", False),
    "value": ("math_value", True),
}
FEELINGS = {  # the learner's own answer to "how do you feel about maths?"
    "love": {"math_enjoy": 0.95, "test_worry": 0.2},
    "ok": {"math_enjoy": 0.65},
    "meh": {"math_enjoy": 0.3},
    "stressful": {"math_enjoy": 0.3, "test_worry": 0.85},
}
FEELING_LABEL = {"love": "loves it", "ok": "it's okay", "meh": "meh", "stressful": "stressful"}


@dataclass
class Trait:
    """Weighted average of signals. Confidence grows with evidence."""

    wsum: float = 0.0
    wtot: float = 0.0

    @property
    def score(self) -> float:
        return round(self.wsum / self.wtot, 3) if self.wtot else 0.5

    @property
    def conf(self) -> float:
        return min(1.0, 0.34 * self.wtot)

    def add(self, value: float, weight: float = 1.0) -> None:
        self.wsum += value * weight
        self.wtot += weight


@dataclass
class Profile:
    nickname: str = "Hero"
    companion: str = "sherlock"
    age: int | None = None
    board: str = "CBSE"
    language: str = "English"
    colors: dict[str, str] = field(
        default_factory=lambda: {"primary": "#2f7cf6", "accent": "#ffb020"}
    )
    grade: int = 8
    story_override: str | None = None
    tags: dict[str, float] = field(default_factory=dict)
    modality: dict[str, float] = field(
        default_factory=lambda: {"video": 1.0, "interactive": 1.0, "text": 1.0}
    )
    reading: dict[str, float] = field(
        default_factory=lambda: {"notes": 1.0, "full": 1.0, "examples": 1.0}
    )  # which textbook style they read
    thinking: dict[str, float] = field(
        default_factory=lambda: {
            "analytical": 1.0,
            "logical": 1.0,
            "reflective": 1.0,
            "creative": 1.0,
        }
    )
    traits: dict[str, Trait] = field(default_factory=lambda: {t: Trait() for t in TRAITS})
    social: str = "companion"
    feedback: dict[str, float] = field(
        default_factory=lambda: {"hint": 0.0, "show": 0.0, "try": 0.0}
    )
    spice: int = 2
    mood: str = "happy"
    mastery: dict[str, float] = field(default_factory=dict)
    feeling: str | None = None
    feeling_themes: list[str] = field(default_factory=list)
    help_style: str | None = None
    insights: list[str] = field(default_factory=list)
    formats: dict[str, int] = field(default_factory=dict)
    practice: dict[str, list[int]] = field(default_factory=dict)  # concept -> [right, tried]
    skipped: list[str] = field(default_factory=list)  # levels skipped (to revisit)
    off_topic: int = 0  # questions with no maths in them
    setup: str = "full"  # "quick" (1-minute start) or "full"
    bonus: int = 0  # optional bonus answers given later (quick path)
    events: int = 0

    # ---------- event handling ----------
    def apply(self, ev: dict[str, Any]) -> None:
        """Updates the learner profile from one event (player card, vibe cards, feelings, lesson results…). Everything adaptive reads this."""
        kind, d = ev.get("type"), ev.get("data", {}) or {}
        self.events += 1
        if kind == "player":
            self.nickname = (d.get("name") or self.nickname).strip()[:20] or "Hero"
            self.companion = d.get("guide", self.companion)
            self.colors.update({k: v for k, v in d.items() if k in ("primary", "accent") and v})
            if d.get("grade"):
                self.grade = int(d["grade"])
            if d.get("age"):
                self.age = int(d["age"])
            if d.get("board") in ("CBSE", "ICSE", "State", "Other"):
                self.board = d["board"]
            if d.get("language") in ("English", "Hindi", "Bengali", "Hinglish"):
                self.language = d["language"]
        elif kind == "crew":
            self.nickname = (d.get("nickname") or self.nickname)[:16]
            self.companion = d.get("companion", self.companion)
            self.colors.update({k: v for k, v in d.items() if k in ("primary", "accent") and v})
        elif kind == "grade":
            self.grade = int(d.get("grade", self.grade))
        elif kind == "backpack":
            items = d.get("items", [])
            for i, item in enumerate(items):
                tag = ITEM_TAGS.get(item)
                if tag:
                    self._tag(tag, 1.0 - i * 0.12)
            for tag in d.get("extra_tags", []):
                self._tag(tag, 0.6)
        elif kind == "off_topic":
            self.off_topic += 1
        elif kind == "skipped_level":
            t = str(d.get("title", ""))[:60]
            if t and t not in self.skipped:
                self.skipped.append(t)
        elif kind == "setup":
            self.setup = "quick" if d.get("path") == "quick" else "full"
        elif kind == "bonus":
            self.bonus += 1
        elif kind == "this_or_that":
            ms = float(d.get("ms", 2500))
            self._tag(d["picked"], 0.5 + (0.25 if ms < 1500 else 0))
        elif kind == "worlds":
            for i, tag in enumerate(d.get("picked", [])):
                self._tag(tag, 0.9 - i * 0.15)
        elif kind == "hint_open":
            order = int(d.get("order", 1))
            w = d.get("w")
            self.modality[d["kind"]] = self.modality.get(d["kind"], 1.0) + (
                float(w) if isinstance(w, (int, float)) else 2.0 if order == 1 else 0.6
            )
        elif kind == "machine":
            action = d.get("action")
            bump = {
                "gears": "analytical",
                "predict": "logical",
                "invent": "creative",
                "odd_input": "creative",
            }.get(str(action))
            if bump:
                self.thinking[bump] += 1.0
            if action == "predict" and d.get("pause_ms", 0) > 4000:
                self.thinking["reflective"] += 1.0
            if action == "predict" and d.get("tries_before", 0) <= 3:
                self.thinking["logical"] += 0.5
        elif kind == "scenario":
            for trait, value in SCENARIOS.get(d.get("item", ""), {}).get(d.get("choice", ""), []):
                if trait == "social":
                    self.social = "team" if d.get("choice") == "ask_crew" else self.social
                elif trait.startswith("feedback_"):
                    self.feedback[trait.split("_")[1]] += value
                else:
                    self.traits[trait].add(value, float(d.get("weight", 1)))
        elif kind == "two_friends":
            # value: -1 (fully like Ria, growth) .. +1 (fully like Kabir, fixed)
            v = float(d.get("value", 0))
            self.traits["growth_mindset"].add(round((1 - v) / 2, 3), float(d.get("weight", 1)))
        elif kind == "friends":
            v = max(-1.0, min(1.0, float(d.get("value", 0))))
            topic = d.get("topic")
            if topic == "help":  # Ria asks for help, Kabir works it out alone
                self.help_style = "asks" if v < -0.2 else "solo" if v > 0.2 else "mix"
                self.social = "team" if v < -0.2 else self.social
                self.feedback["hint" if v < 0 else "try"] += abs(v)
            elif topic in FRIENDS:
                trait, ria_high = FRIENDS[topic]
                score = (1 - v) / 2 if ria_high else (1 + v) / 2
                self.traits[trait].add(round(score, 3), 2.0)
        elif kind == "feeling":
            choice = d.get("choice")
            if choice in FEELINGS:
                self.feeling = choice
                for trait, val in FEELINGS[choice].items():
                    self.traits[trait].add(val, 1.5)
            for t in d.get("themes", []):
                if t not in self.feeling_themes:
                    self.feeling_themes.append(t)
            if "tests" in d.get("themes", []):
                self.traits["test_worry"].add(0.85, 1.0)
        elif kind == "insight":
            label = str(d.get("label", ""))[:80]
            if label and label not in self.insights:
                self.insights.append(label)
                self.traits["curiosity"].add(0.9, 0.7)
        elif kind == "practice":
            cid = str(d.get("concept", ""))[:20]
            r = self.practice.setdefault(cid, [0, 0])
            r[1] += 1
            r[0] += 1 if d.get("correct") else 0
            if d.get("correct"):
                self.traits["persistence"].add(0.7, 0.2)
        elif kind == "format":
            # "Show it my way": what they pick is the strongest signal of how they like to learn
            f = str(d.get("kind", ""))[:20]
            self.formats[f] = self.formats.get(f, 0) + 1
            m = {
                "textbook": "text",
                "picture": "text",
                "animation": "video",
                "ai_video": "video",
                "hands_on": "interactive",
                "board": "interactive",
            }.get(f)
            if m:
                self.modality[m] = self.modality.get(m, 1.0) + 0.8
        elif kind == "reading":
            # which version of the textbook page they read, and for how long: opening counts a little, staying counts more
            st = str(d.get("style", ""))
            if st in self.reading:
                secs = max(0.0, min(float(d.get("ms", 0) or 0) / 1000, 120.0))
                self.reading[st] += (0.3 if d.get("picked") else 0) + min(secs / 40, 1.5)
        elif kind == "social":
            self.social = d.get("choice", self.social)
        elif kind == "spice":
            self.spice = int(d.get("level", 2))
            self.traits["challenge"].add({1: 0.2, 2: 0.5, 3: 0.9}[self.spice], 0.5)
            self.mood = d.get("mood", self.mood)
        elif kind == "lesson":
            # In-lesson signals (behaviour layer, SPEC §4.3)
            if d.get("retry_after_wrong"):
                self.traits["persistence"].add(0.8, 0.5)
            if d.get("opened_twist"):
                self.traits["curiosity"].add(0.9, 0.5)

    def _tag(self, tag: str, w: float) -> None:
        self.tags[tag] = round(self.tags.get(tag, 0) + w, 3)

    # ---------- derived views ----------
    @staticmethod
    def _norm(d: dict[str, float]) -> dict[str, float]:
        total = sum(d.values()) or 1
        return {k: round(v / total, 3) for k, v in d.items()}

    def top_tags(self, n: int = 3) -> list[str]:
        return [t for t, _ in sorted(self.tags.items(), key=lambda kv: -kv[1])[:n]]

    def age_years(self) -> int:
        return self.age or self.grade + 5

    def story_key(self) -> str:
        if self.story_override:
            return self.story_override
        scores: dict[str, float] = {}
        for tag, w in self.tags.items():
            key = TAG_TO_STORY.get(tag)
            if key:
                scores[key] = scores.get(key, 0) + w
        return max(scores, key=lambda k: scores[k]) if scores else "movies"

    def top(self, d: dict[str, float]) -> str:
        return max(d, key=lambda k: d[k])

    def modality_pref(self) -> str:
        return self.top(self.modality)

    def thinking_style(self) -> str:
        return self.top(self.thinking)

    def trait(self, name: str) -> float | None:
        """Trait score if we're confident enough to act on it, else None."""
        t = self.traits[name]
        return t.score if t.conf >= 0.6 else None

    def feedback_pref(self) -> str:
        if not any(self.feedback.values()):
            return "hint"
        return self.top(self.feedback)

    def to_dict(self) -> dict[str, Any]:
        """The profile as JSON for the screens (no secrets)."""
        return {
            "nickname": self.nickname,
            "companion": self.companion,
            "colors": self.colors,
            "grade": self.grade,
            "age": self.age,
            "board": self.board,
            "language": self.language,
            "interests": [
                {"tag": t, "label": TAG_LABEL.get(t, t), "w": round(w, 2)}
                for t, w in sorted(self.tags.items(), key=lambda kv: -kv[1])
            ],
            "story": self.story_key(),
            "modality": self._norm(self.modality),
            "reading": self._norm(self.reading),
            "reading_style": max(self.reading, key=lambda k: self.reading[k]),
            "thinking": self._norm(self.thinking),
            "traits": {
                k: {"score": v.score, "conf": round(v.conf, 2)} for k, v in self.traits.items()
            },
            "social": self.social,
            "feedback": self.feedback_pref(),
            "spice": self.spice,
            "mood": self.mood,
            "mastery": self.mastery,
            "feeling": self.feeling,
            "feeling_themes": self.feeling_themes,
            "help_style": self.help_style,
            "insights": self.insights,
            "formats": self.formats,
            "setup": self.setup,
            "bonus": self.bonus,
            "practice": self.practice,
        }

    # ---------- parent card (SPEC §3A "What parents see") ----------
    def parent_card(self) -> list[str]:
        """Plain-language lines for the parent summary: interests, how they like to learn, persistence, what to try at home."""
        lines: list[str] = []
        likes = [TAG_LABEL.get(t, t) for t in self.top_tags(3)]
        if likes:
            joined = ", ".join(likes[:-1]) + (" and " if len(likes) > 1 else "") + likes[-1]
            lines.append(f"Loves {joined}. Lessons are set in {self.story_key()} worlds.")
        m = self.modality_pref()
        lines.append(
            {
                "interactive": "Learns best hands-on: lessons open with something to drag and try.",
                "video": "Likes to watch first: lessons open with a short animation.",
                "text": "Likes to read and think: lessons open with a short explanation and a diagram.",
            }[m]
        )
        if m == "text" or max(self.reading.values()) > 1.6:
            rs = max(self.reading, key=lambda k: self.reading[k])
            lines.append(
                {
                    "notes": "Reads best from short notes: the textbook page opens as quick notes.",
                    "full": "Likes the full working, step by step, like the textbook.",
                    "examples": "Likes solved examples before the rule: the page opens with two examples.",
                }[rs]
            )
        lines.append(
            {
                "analytical": "Likes breaking problems into parts, so we show each piece.",
                "logical": "Likes seeing why each step follows, so we explain with “if… then…”.",
                "reflective": "Likes the big picture first, then the steps.",
                "creative": "Enjoys “what if?” twists, so we add a creative challenge after each problem.",
            }[self.thinking_style()]
        )
        fb = self.feedback_pref()
        lines.append(
            {
                "hint": "Prefers a small hint before seeing the answer.",
                "show": "Prefers to be shown how, then try the next one.",
                "try": "Likes another go before getting any help.",
            }[fb]
        )
        worry = self.trait("test_worry")
        if worry is not None and worry >= 0.6:
            lines.append(
                "Gets a little nervous with tests, so we never use timers and call questions “challenges”."
            )
        ch = self.trait("challenge")
        if ch is not None and ch >= 0.7:
            lines.append("Enjoys a stretch, so we offer spicy bonus problems.")
        elif ch is not None and ch <= 0.3:
            lines.append("Builds confidence with easier starts before harder ones.")
        per = self.trait("persistence")
        if per is not None and per < 0.45:
            lines.append("Does best with short steps and early hints.")
        if self.feeling:
            about = f" Mentioned: {', '.join(self.feeling_themes)}." if self.feeling_themes else ""
            lines.append(f"Says maths feels: {FEELING_LABEL[self.feeling]}.{about}")
        mind = self.trait("growth_mindset")
        if mind is not None and mind < 0.45:
            lines.append(
                "Leans towards “some people are just maths people”, so we praise effort and strategy and show progress."
            )
        elif mind is not None and mind >= 0.7:
            lines.append("Believes practice makes you better at maths. A great base to build on.")
        val = self.trait("math_value")
        if val is not None and val < 0.45:
            lines.append(
                "Doesn't yet see where maths is useful, so each mission opens with a real-life link."
            )
        if self.insights:
            lines.append(f"Discovered on the play boards: {'; '.join(self.insights[:4])}.")
        if self.formats:
            names = {
                "textbook": "textbook page",
                "animation": "animation",
                "ai_video": "AI video",
                "hands_on": "hands-on",
                "picture": "picture",
                "board": "play board",
                "story": "story",
            }
            picks = sorted(self.formats.items(), key=lambda kv: -kv[1])
            lines.append(
                "Chose to see lessons as: "
                + ", ".join(f"{names.get(k, k)} ×{v}" for k, v in picks)
                + "."
            )
            verb = {
                "textbook": "reading",
                "animation": "watching",
                "ai_video": "watching",
                "hands_on": "trying things hands-on",
                "picture": "looking at pictures",
                "board": "free exploring",
            }
            top = next((k for k, _ in picks if k in verb), None)
            if top:
                lines.append(
                    f"Seems to learn best by {verb[top]}: worth offering that first at home too."
                )
        if self.practice:
            right = sum(v[0] for v in self.practice.values())
            tried = sum(v[1] for v in self.practice.values())
            ranked = sorted(
                ((v[0] / v[1], k) for k, v in self.practice.items() if v[1] >= 2), reverse=True
            )
            line = f"Practice: {right} of {tried} questions right."
            if len(ranked) >= 2 and ranked[0][0] > ranked[-1][0]:
                line += (
                    f" Strongest: {content.concept(ranked[0][1])['title'].lower()};"
                    f" worth more practice: {content.concept(ranked[-1][1])['title'].lower()}."
                )
            lines.append(line)
        if self.help_style == "solo":
            lines.append("Likes to work things out alone first, so hints wait until asked.")
        if self.off_topic >= 3:
            lines.append(
                f"Asked {self.off_topic} questions that weren't about maths; the guide kindly steered back each time "
                "(and suggested a short break when they came in a row)."
            )
        if self.skipped:
            lines.append(
                "Skipped for now, worth revisiting: "
                + ", ".join(t.lower() for t in self.skipped)
                + "."
            )
        if self.setup == "quick":
            lines.append(
                f"Used the 1-minute quick start; answered {self.bonus} optional bonus question{'s' if self.bonus != 1 else ''} later."
                " The guide keeps learning from how they play."
            )
        return lines
