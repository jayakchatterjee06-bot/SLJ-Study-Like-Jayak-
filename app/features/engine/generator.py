"""Live problem generator.

Python picks the numbers (inside the teacher's ranges) and computes the answer.
The AI writes a fresh story around those numbers, set in the child's world,
and picks the object. Everything it returns is validated; if anything is off,
or there is no API key, a template story with fresh random numbers is used.

Ported from Quest Companion v68.3 (backend/app/generator.py).
"""

from __future__ import annotations

import json
import random
import re
from typing import Any

from app.features.engine import content
from app.features.engine.concepts import SPECS, answer_strings, fit
from app.features.engine.llm import TextModel
from app.features.engine.profile import TAG_LABEL, Profile

EMOJI_ONE = re.compile(r"^[\U0001F300-\U0001FAFF☀-➿⭐⭕\U0001F000-\U0001F2FF]️?$")
BANNED = re.compile(
    r"\b(kill|killed|blood|die|died|dead|gun|knife|hate|stupid|dumb|ugly|bomb|war|fight|hurt|steal|stole|drunk|alcohol)\b",
    re.I,
)
PII = re.compile(r"\b(phone|school|address|e-?mail|surname|where do you live|password)\b", re.I)

LANG = {
    "English": "simple English",
    "Hindi": "simple Hindi (Devanagari script)",
    "Bengali": "simple Bengali (Bengali script)",
    "Hinglish": "Hinglish (Hindi and English mixed, Roman script), the way Indian teens chat",
}

SYSTEM = """You write one short maths word problem for a Class {grade} student (about {age} years old) in India.
Rules:
- Topic: {topic}. Situation: {brief}
- Use exactly these numbers, written as digits (negative numbers like -5): {numbers}. Use no other numbers at all.
- Never state, hint or work out the answer.
- Set it in the child's world: {place}. Make it vivid and fun, connected to what they love: {loves}.
- 2 or 3 short sentences in "story" (max 18 words each), then one question in "question".
- "item" is one concrete object from the story, and "emoji" is a single emoji for it.
- "unit" is the plural word for the things being counted or arranged (e.g. tiles, chairs, plants); "unit_one" is its singular.
- Write in {language}. Keep the numbers as digits.
- Friendly situations only: nothing violent, scary or sad. Never ask for personal information.
Reply with JSON only: {{"emoji": "🏏", "item": "cricket bat", "unit": "tiles", "unit_one": "tile", "story": "...", "question": "...?"}}"""


COMPOSE = """You are the question designer of a maths app for a Class {grade} student in India (about {age}).
Topic: {topic}. Pick the NEXT question for this student and write it.

QUESTION SHAPES YOU MAY USE (choose exactly one "shape"):
{shapes}

ABOUT THE STUDENT: loves {loves}; world: {place}. Level: {level}. Shapes already done in this topic: {seen}.
Their last mistakes: {mistakes}. What they asked for: {asked}.
Choose the shape that best helps THEM now: something new to them, a shape that works on their mistake, or what they asked for.
Pick your own numbers of about the size in the example (the app checks them; numbers that don't fit are rejected).

Rules for the question:
- Use exactly the numbers in "numbers", written as digits (negatives like -5), in the order the shape lists them, and no other numbers.
- Never state, hint or work out the answer. Friendly situations only. Never ask for personal information.
- 1-3 short sentences in "story" (max 22 words each), then one question in "question" ending with "?".
- "item" is one concrete object from the story, "emoji" a single emoji for it; "unit"/"unit_one": the plural/singular of what is counted.
- Write in {language}. Keep the numbers as digits.
Reply with JSON only: {{"shape": "...", "numbers": [...], "why": "one short reason", "emoji": "🏏", "item": "bat", "unit": "tiles", "unit_one": "tile", "story": "...", "question": "...?"}}"""


def compose(
    choices: list[str],
    profile: Profile,
    model: TextModel | None,
    rng: random.Random,
    spice: int,
    seen: list[str],
    mistakes: list[str],
    asked: str = "",
) -> dict[str, Any] | None:
    """The AI chooses WHICH kind of question comes next for this child, picks the numbers and writes it.
    The engine then fits the numbers to the shape, computes the answer and checks the wording. None if anything fails."""
    if model is None:
        return None
    info = content.class_info(profile.grade, profile.board)
    lines = []
    for cid in choices:
        c, spec = content.concept(cid), SPECS[cid]
        ex = spec.pick(spice, rng)
        lines.append(
            f'- "{cid}" ({c["title"]}): {fill(c["brief"], ex)} Numbers, in order: {spec.story_numbers(ex)} (example).'
            + (
                ' Also give "axis": "x" or "y".'
                if cid in ("co_reflect", "co_axis", "co_axisdist")
                else ""
            )
            + (
                " Give the number negative for LEFT or DOWN (the story uses its size with left/right/up/down)."
                if cid == "co_axis"
                else ""
            )
            + (
                ' In "numbers" give dx negative for LEFT and dy negative for DOWN (the story uses the sizes with left/right/up/down).'
                if cid == "co_translate"
                else ""
            )
        )
    loves = [TAG_LABEL.get(t, t) for t in profile.top_tags(4)]
    system = COMPOSE.format(
        grade=info["grade"],
        age=profile.age_years(),
        topic=info["topic"],
        shapes="\n".join(lines),
        loves=", ".join(loves) or "anything",
        place=world(profile)["place"],
        level={1: "gentle", 2: "medium", 3: "spicy"}.get(spice, "medium"),
        seen=", ".join(seen) or "none",
        mistakes=", ".join(mistakes) or "none",
        asked=asked or "nothing special",
        language=LANG.get(profile.language, "simple English"),
    )
    # The source sent the child's nickname as the user text; no names go to the AI provider here.
    text = model.complete(system, "{}", max_tokens=500, json=True)
    gen = _json_object(text)
    shape = str(gen.get("shape", "")).strip()
    if shape not in choices:
        return None
    nums = [
        int(v)
        for v in gen.get("numbers") or []
        if isinstance(v, (int, float)) and float(v).is_integer()
    ]
    p = fit(shape, nums, {"axis": str(gen.get("axis", "x")).strip().lower()[:1]})
    if not p or not SPECS[shape].story_numbers(p):
        return None
    ok, why = validate(gen, shape, p)
    if not ok:
        return None
    for k in ("unit", "unit_one"):
        if not re.fullmatch(r"[A-Za-z]{2,16}", str(gen.get(k, ""))):
            gen.pop(k, None)
    if "unit" not in gen or "unit_one" not in gen:
        gen.pop("unit", None)
        gen.pop("unit_one", None)
    gen.update(
        {
            "source": "ai",
            "params": p,
            "cid": shape,
            "notes": [
                f"**AI chose the question**: *{content.concept(shape)['title']}*"
                + (f" ({str(gen.get('why'))[:90]})" if gen.get("why") else ""),
                "Numbers fitted and the answer computed by the engine; wording checked (numbers, no answer leak, length, safety)",
            ],
        }
    )
    return gen


def _json_object(text: str) -> dict[str, Any]:
    """The JSON object inside a model's reply. Raises if there is none (callers fall back)."""
    found = re.search(r"\{.*\}", text, re.S)
    if found is None:
        raise AttributeError("no JSON object in the reply")
    data: dict[str, Any] = json.loads(found.group(0))
    return data


def world(profile: Profile) -> dict[str, Any]:
    w = content.stories()
    chosen: dict[str, Any] = w.get(profile.story_key(), w["movies"])
    return chosen


def fill(text: str, facts: dict[str, Any]) -> str:
    class D(dict[str, Any]):
        def __missing__(self, k: str) -> str:
            return "{" + k + "}"

    return text.format_map(D(facts))


def _template(
    cid: str, p: dict[str, Any], profile: Profile, rng: random.Random, avoid: int | None = None
) -> dict[str, Any]:
    c, w = content.concept(cid), world(profile)
    emoji, item = rng.choice(w["items"])
    choices = [i for i in range(len(c["templates"])) if i != avoid] or [0]
    ti = rng.choice(choices)
    t = c["templates"][ti]
    if t.get("emoji"):  # the story's own object (lift, robot, star) beats the world's
        emoji, item = t["emoji"], t.get("item", item)
    ctx = {
        **p,
        "place": w["place"],
        "where": w.get("where", "the park"),
        "people": w["people"],
        "item": item,
        "nick": profile.nickname,
    }
    story = fill(t["story"], ctx)
    story = re.sub(
        r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), story
    )  # "…plants. The players…"
    return {
        "emoji": emoji,
        "item": item,
        "story": story,
        "question": fill(t["question"], ctx),
        "source": "template",
        "template": ti,
        "label": t.get("label"),
        "axis": t.get("axis"),
        "unit": t.get("unit"),
        "unit_one": t.get("unit_one"),
    }


def validate(gen: dict[str, Any], cid: str, p: dict[str, Any]) -> tuple[bool, str]:
    """Checks an AI-written story: right numbers present, no answer leak, length, one emoji, safe wording."""
    try:
        emoji, item = str(gen["emoji"]).strip(), str(gen["item"]).strip()
        story, question = str(gen["story"]).strip(), str(gen["question"]).strip()
    except Exception:
        return False, "missing fields"
    text = f"{story} {question}"
    if not EMOJI_ONE.match(emoji):
        return False, "emoji is not a single picture"
    if not re.fullmatch(r"[A-Za-z][A-Za-z '-]{1,30}", item) or len(item.split()) > 3:
        return False, "item name"
    need = SPECS[cid].story_numbers(p)
    found = content.numbers_in(text)
    if any(n not in found for n in need):
        return False, "missing a number"
    if any(n not in need and n != 0 for n in found):
        return False, "extra numbers (could leak the answer)"
    if SPECS[cid].kind != "number" and any(s in text for s in answer_strings(cid, p)):
        return False, "leaked the answer"
    if len(text.split()) > 70:
        return False, "too long"
    if any(len(s.split()) > 24 for s in re.split(r"[.!?]", text)):
        return False, "sentence too long"
    if not question.endswith("?"):
        return False, "question format"
    if BANNED.search(text) or PII.search(text):
        return False, "unsafe wording"
    return True, ""


def generate(
    cid: str,
    profile: Profile,
    model: TextModel | None = None,
    rng: random.Random | None = None,
    spice: int | None = None,
    theme_hint: str | None = None,
    keep: dict[str, Any] | None = None,
    avoid: int | None = None,
    avoid_story: str | None = None,
    choices: list[str] | None = None,
    seen: list[str] | None = None,
    mistakes: list[str] | None = None,
    asked: str = "",
) -> dict[str, Any]:
    """keep = reuse these numbers (same problem, new situation); avoid = template index not to reuse;
    avoid_story = the old story, so the AI writes a genuinely different situation.
    choices = question shapes allowed next: the live AI picks one for this child (offline: cid, chosen by the scheduler)."""
    rng = rng or random.Random()
    note: str | None = None
    if model is not None and choices and not keep and not theme_hint:
        try:
            composed = compose(
                choices,
                profile,
                model,
                rng,
                spice or profile.spice,
                seen or [],
                mistakes or [],
                asked,
            )
            if composed:
                return composed
            note = "AI's question didn't pass the checks, so the engine chose one"
        except Exception as e:
            note = f"AI question designer unavailable ({type(e).__name__}), so the engine chose one"
    spec, c = SPECS[cid], content.concept(cid)
    p = dict(keep) if keep else spec.pick(spice or profile.spice, rng)
    notes: list[str] = []
    gen: dict[str, Any] | None = None
    if model is not None:
        try:
            info = content.class_info(profile.grade, profile.board)
            loves = [TAG_LABEL.get(t, t) for t in profile.top_tags(4)]
            if theme_hint:
                loves.insert(0, theme_hint)
            need = spec.story_numbers(p)
            system = SYSTEM.format(
                grade=info["grade"],
                age=profile.age_years(),
                topic=f"{info['topic']}: {c['title']}",
                brief=fill(c["brief"], p),
                numbers=", ".join(map(str, need)) or "NONE (no numbers at all)",
                place=theme_hint or world(profile)["place"],
                loves=", ".join(loves) or "anything",
                language=LANG.get(profile.language, "simple English"),
            )
            if avoid_story:
                system += (
                    "\n- The child asked for a DIFFERENT example. Use a completely different everyday situation "
                    f"(not the same kind of scene as this one): {avoid_story}"
                )
            # The source also sent the child's nickname here; no names go to the AI provider.
            user = json.dumps(
                {"numbers": need, "example_templates": c["templates"]}, ensure_ascii=False
            )
            text = model.complete(system, user, max_tokens=350, json=True)
            gen = _json_object(text)
            ok, why = validate(gen, cid, p)
            if ok:
                for k in ("unit", "unit_one"):  # keep only a plain word, else fall back to "tiles"
                    if not re.fullmatch(r"[A-Za-z]{2,16}", str(gen.get(k, ""))):
                        gen.pop(k, None)
                if "unit" not in gen or "unit_one" not in gen:
                    gen.pop("unit", None)
                    gen.pop("unit_one", None)
                gen["source"] = "ai"
                notes.append(
                    "Story **written live by AI**, then checked: right numbers, no answer leak, length, safety"
                )
            else:
                notes.append(f"AI story rejected ({why}), so a template story is used")
                gen = None
        except Exception as e:
            notes.append(f"AI unavailable ({type(e).__name__}), so a template story is used")
            gen = None
    if gen is None:
        gen = _template(cid, p, profile, rng, avoid)
        if model is None:
            notes.append(
                "Offline mode: template story with fresh random numbers (add an API key for AI-written stories)"
            )
    if note:
        notes.insert(0, note)
    gen.update({"params": p, "notes": notes, "cid": cid})
    return gen
