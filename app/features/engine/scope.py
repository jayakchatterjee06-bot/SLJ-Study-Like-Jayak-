"""Maths focus: every free-typed request must be about maths or this lesson.

Commands that change HOW the maths is shown (formats, themes, hints, easier/harder) are handled by
the controller before this. Everything else the student types comes through `classify()`:
  maths      -> answered (by the AI with strict on-topic rules, or the offline FAQ)
  off_topic  -> not answered; a friendly redirect that links their interest back to the lesson
  unclear    -> treated as a question about the current problem ("why?", "huh, how?")
The AI's own reply must also declare itself on-topic, or it is replaced (see tutor.py).

Ported from Quest Companion v68.3 (backend/app/scope.py).
"""

from __future__ import annotations

import random
import re
from typing import Any


def R(p: str) -> re.Pattern[str]:
    return re.compile(p, re.I)


MATHS = R(
    r"\b(maths?|mathematics|numbers?|digits?|add\w*|plus|sum|total|subtract\w*|minus|take away|differen\w*|"
    r"multipl\w*|times|product|divid\w*|share|half|halve|double|twice|equal\w*|zero|negative|positive|integers?|"
    r"below|above|greater|bigger|smaller|count\w*|square\w*|roots?|cubes?|power|exponent|"
    r"coordinat\w*|axis|axes|origin|graph|plot\w*|points?|quadrant|midpoint|middle|distance|grid|line|"
    r"pythagoras|triangle|angle|area|perimeter|shape|pattern|formula|rule|method|calculat\w*|solve|solution|"
    r"temperature|degrees?|basement|tiles?|lockers?|odd|even|fraction|percent\w*|ratio|ncert)\b|[\d+\−×÷=√²]|\s-\d"
)
# Things that are clearly not maths. A match here with NO maths word = off-topic.
OFF = R(
    r"\b(joke|jokes|riddle|song|songs|lyrics|sing|dance|poem|poetry|essay|letter|story about|"
    r"movie|movies|film|series|netflix|youtube|instagram|tiktok|reels?|anime|cartoon|"
    r"ipl|match score|who won|scorecard|world cup|player stats?|"
    r"weather|news|politic\w*|election|prime minister|president|celebrit\w*|actor|actress|"
    r"history|geography|biology|chemistry|physics|science|english|hindi|bengali|grammar|social studies|"
    r"capital of|who is|who was|when did|where is|tell me about|"
    r"game cheats?|cheat codes?|free fire|pubg|bgmi|minecraft seeds?|roblox|fortnite|"
    r"girlfriend|boyfriend|crush|date|love you|marry|"
    r"recipe|cook\w*|shopping|buy|price of|phone|iphone|"
    r"hack\w*|password|chat with me|be my friend|let'?s talk|bored|play a game|"
    r"favou?rite|do you (like|love|have|eat|sleep|watch|play)|what do you (like|eat|do for fun)|pets?)\b"
)
# Short words that mean "explain this problem to me"
LESSON_REF = R(
    r"^\s*(why|how|what|huh|eh|again|really|sure|ok|okay|hmm+|wait|help|stuck|confused|\?+)\b|"
    r"\b(this|that|it|the problem|the question|the answer|my answer|step|example|examples|another way|dif+e?re?n?t (way|example)|situation|instead)\b"
)
WORLD_WORDS = {
    "cricket": "cricket",
    "ipl": "cricket",
    "football": "football",
    "messi": "football",
    "ronaldo": "football",
    "movie": "movies",
    "movies": "movies",
    "film": "movies",
    "netflix": "movies",
    "song": "music",
    "songs": "music",
    "music": "music",
    "sing": "music",
    "dance": "music",
    "game": "gaming",
    "games": "gaming",
    "minecraft": "gaming",
    "roblox": "gaming",
    "free fire": "gaming",
    "pubg": "gaming",
    "bgmi": "gaming",
    "fortnite": "gaming",
    "space": "space",
    "rocket": "space",
    "recipe": "cooking",
    "cook": "cooking",
    "cooking": "cooking",
    "food": "cooking",
    "animal": "animals",
    "dog": "animals",
    "cat": "animals",
    "drawing": "art",
    "art": "art",
    "anime": "art",
    "cartoon": "art",
}


def classify(text: str) -> str:
    t = (text or "").strip()
    if not t:
        return "unclear"
    has_maths = bool(MATHS.search(t))
    if OFF.search(t) and not has_maths:
        return "off_topic"
    if has_maths or LESSON_REF.search(t) or len(t.split()) <= 3:
        return "maths" if has_maths else "unclear"
    return "off_topic_maybe"  # long, no maths words: the AI decides (strictly); offline we redirect


def interest(text: str) -> str | None:
    low = (text or "").lower()
    for w, key in WORLD_WORDS.items():
        if re.search(rf"\b{re.escape(w)}\b", low):
            return key
    return None


OPENERS = [
    "That one's not maths, so I'll leave it for now 🙂",
    "I'm your maths companion, so I'll skip that one 🙂",
    "Good try! But I only do maths here 🙂",
]


SUBJECTS = R(
    r"\b(science|physics|chemistry|biology|history|geography|civics|social studies|english|hindi|bengali|sanskrit|"
    r"evs|computer|economics)\b"
)
WORK = R(
    r"\b(homework|essay|project|assignment|worksheet|notes|answer key|test|exam|letter|paragraph)\b"
)


def redirect(text: str, ctx: dict[str, Any] | None, rng: random.Random | None = None) -> str:
    """Kind, honest 'back to maths', in three tiers:
    1. other subjects' homework  -> who can help, and the maths that might be in it
    2. friendly chat / trivia    -> one warm line, a bridge from their interest, back to the mission
    3. many in a row             -> suggest a short break (the parent card notes it)"""
    rng = rng or random.Random()
    t = text or ""
    mission = (
        f" Your problem is waiting: **{ctx['question']}**" if ctx and ctx.get("question") else ""
    )
    streak = int((ctx or {}).get("off_streak", 0))
    if re.search(r"\b(bored|boring)\b", t, re.I):
        return (
            "Bored? Let's switch it up! Try **🎬 AI video**, the **🧪 play board**, or say *challenge me* for a spicy one."
            + mission
        )
    sub = SUBJECTS.search(t)
    if sub and (WORK.search(t) or re.search(r"\b(help|explain|answer|do|write)\b", t, re.I)):
        return (
            f"That's one for your **{sub.group(1)}** teacher or a grown-up at home. 🙂 If there's maths in it (graphs, units, "
            "percentages, measurements), bring that part here and we'll work it out together!"
            + mission
        )
    if streak in (2, 6):  # the 3rd (and 7th) in a row: suggest a break once, not on every message
        return (
            "Sounds like your brain wants a little break. 🙂 Stand up, stretch, grab some water, and come back in two minutes."
            + mission
        )
    if WORK.search(t) and not MATHS.search(t):
        return (
            "I can only help with the maths part, but I'd love to! 🙂 Paste the maths question and we'll go step by step."
            + mission
        )
    out = [rng.choice(OPENERS)]
    world = interest(t)
    if world and ctx:
        out.append(f"But I can set this problem in **{world}**! Just say *make it about {world}*.")
    elif not ctx or not ctx.get("question"):
        out.append("Ask me anything about numbers, squares or coordinates!")
    return " ".join(out) + mission
