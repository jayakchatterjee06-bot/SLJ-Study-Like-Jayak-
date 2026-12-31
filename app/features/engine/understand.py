"""Read a child's request ONCE: what do they want done, and with what details?

One reader for the requests that have a clear action, used first in BOTH modes, so a request is never lost because
some other pattern matched first or because GPT only chatted back. It returns an Intent with slots:
numbers / size (8 × 8) / rectangle / point, objects (balloons → 🎈) and a decoration (a fairy on each tile), colour,
place or theme, bigger / smaller, language, feelings, and things the app can't do (said honestly).
Requests it doesn't recognise return None and go on to the rest of the tutor (and to GPT in GPT-led mode).

Ported from Quest Companion v68.3 (backend/app/understand.py).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


def R(p: str) -> re.Pattern[str]:
    return re.compile(p, re.I)


COLOURS = {
    "red": "#dc2626",
    "blue": "#2563eb",
    "green": "#16a34a",
    "yellow": "#eab308",
    "orange": "#f97316",
    "pink": "#ec4899",
    "purple": "#9333ea",
    "violet": "#7c3aed",
    "brown": "#92400e",
    "black": "#1f2937",
    "grey": "#6b7280",
    "gray": "#6b7280",
    "gold": "#d4a017",
    "golden": "#d4a017",
    "silver": "#94a3b8",
    "white": "#e5e7eb",
    "sky blue": "#38bdf8",
    "light blue": "#38bdf8",
    "dark blue": "#1e3a8a",
    "maroon": "#7f1d1d",
    "teal": "#0d9488",
}

# word (regex) → (emoji, plural noun, singular noun)
OBJECTS = [
    (r"bal+o+ns?|bal+o+n|ballons?", "🎈", "balloons", "balloon"),
    (r"fair(y|ies)", "🧚", "fairies", "fairy"),
    (r"flowers?", "🌸", "flowers", "flower"),
    (r"roses?", "🌹", "roses", "rose"),
    (r"stars?", "⭐", "stars", "star"),
    (r"hearts?", "❤️", "hearts", "heart"),
    (r"apples?", "🍎", "apples", "apple"),
    (r"mangoe?s?", "🥭", "mangoes", "mango"),
    (r"bananas?", "🍌", "bananas", "banana"),
    (r"strawberr(y|ies)", "🍓", "strawberries", "strawberry"),
    (r"grapes?", "🍇", "grapes", "grape"),
    (r"cats?|kittens?", "🐱", "cats", "cat"),
    (r"dogs?|pupp(y|ies)", "🐶", "dogs", "dog"),
    (r"rabbits?|bunn(y|ies)", "🐰", "rabbits", "rabbit"),
    (r"fish(es)?", "🐟", "fish", "fish"),
    (r"birds?", "🐦", "birds", "bird"),
    (r"butterfl(y|ies)", "🦋", "butterflies", "butterfly"),
    (r"unicorns?", "🦄", "unicorns", "unicorn"),
    (r"dinosaurs?|dinos?", "🦖", "dinosaurs", "dinosaur"),
    (r"robots?", "🤖", "robots", "robot"),
    (r"rockets?", "🚀", "rockets", "rocket"),
    (r"cars?", "🚗", "cars", "car"),
    (r"footballs?|soccer balls?", "⚽", "footballs", "football"),
    (r"cricket balls?", "🏏", "cricket balls", "cricket ball"),
    (r"basketballs?", "🏀", "basketballs", "basketball"),
    (r"chocolates?", "🍫", "chocolates", "chocolate"),
    (r"cupcakes?", "🧁", "cupcakes", "cupcake"),
    (r"cakes?", "🎂", "cakes", "cake"),
    (r"cand(y|ies)|sweets?|toffees?", "🍬", "sweets", "sweet"),
    (r"cookies?|biscuits?", "🍪", "cookies", "cookie"),
    (r"ice ?creams?", "🍦", "ice creams", "ice cream"),
    (r"pizzas?", "🍕", "pizzas", "pizza"),
    (r"laddoos?|ladoos?", "🟠", "laddoos", "laddoo"),
    (r"books?", "📚", "books", "book"),
    (r"pencils?", "✏️", "pencils", "pencil"),
    (r"trees?", "🌳", "trees", "tree"),
    (r"kites?", "🪁", "kites", "kite"),
    (r"diyas?|lamps?", "🪔", "diyas", "diya"),
    (r"coins?", "🪙", "coins", "coin"),
    (r"gifts?|presents?", "🎁", "gifts", "gift"),
    (r"suns?", "☀️", "suns", "sun"),
    (r"moons?", "🌙", "moons", "moon"),
    (r"planets?", "🪐", "planets", "planet"),
    (r"trophies|trophy", "🏆", "trophies", "trophy"),
    (r"smile(y|ys|ies)|smiles?", "😊", "smileys", "smiley"),
    (r"eggs?", "🥚", "eggs", "egg"),
    (r"leaf|leaves", "🍃", "leaves", "leaf"),
    (r"shells?", "🐚", "shells", "shell"),
    (r"pandas?", "🐼", "pandas", "panda"),
    (r"lions?", "🦁", "lions", "lion"),
    (r"tigers?", "🐯", "tigers", "tiger"),
    (r"elephants?", "🐘", "elephants", "elephant"),
    (r"ducks?", "🦆", "ducks", "duck"),
    (r"monkeys?", "🐵", "monkeys", "monkey"),
    (r"sandwich(es)?", "🥪", "sandwiches", "sandwich"),
    (r"samosas?", "🥟", "samosas", "samosa"),
    (r"oranges", "🍊", "oranges", "orange"),
    (r"deer", "🦌", "deer", "deer"),
    (r"bears?", "🐻", "bears", "bear"),
    (r"plants?", "🌱", "plants", "plant"),
    (r"pens?", "🖊️", "pens", "pen"),
    (r"chairs?|seats?", "🪑", "chairs", "chair"),
    (r"tiles?", "🟦", "tiles", "tile"),
    (r"bricks?", "🧱", "bricks", "brick"),
    # named characters can't be drawn (copyright): a generic one instead, said honestly (see NAMED)
    (
        r"super ?heroe?s?|super ?m[ae]n|bat ?m[ae]n|spider ?m[ae]n|iron ?m[ae]n|hulks?|captain america|wonder ?wom[ae]n|heroe?s?",
        "🦸",
        "superheroes",
        "superhero",
    ),
    (r"princess(es)?|elsa|anna|disney princess(es)?", "👸", "princesses", "princess"),
    (r"monsters?|pokemons?|pikachus?", "👾", "monsters", "monster"),
    (r"dragons?", "🐉", "dragons", "dragon"),
    (r"aliens?", "👽", "aliens", "alien"),
    (r"ghosts?", "👻", "ghosts", "ghost"),
    (r"wizards?|harry potter", "🧙", "wizards", "wizard"),
    (r"vikings?|knights?|warriors?|soldiers?", "⚔️", "warriors", "warrior"),
    (r"ninjas?", "🥷", "ninjas", "ninja"),
    (r"pirates?", "🏴‍☠️", "pirates", "pirate"),
]
NAMED = re.compile(
    r"\b(super ?m[ae]n|bat ?m[ae]n|spider ?m[ae]n|iron ?m[ae]n|hulk|captain america|wonder ?wom[ae]n|elsa|pikachu|pokemon|"
    r"harry potter|mickey( mouse)?|doraemon|chhota bheem|motu patlu|shin ?chan|sonic|mario)\b",
    re.I,
)
OBJ_RX = [(re.compile(rf"\b({w})\b", re.I), e, pl, sg) for w, e, pl, sg in OBJECTS]

PLACES = R(
    r"\b(?:about|in|at|on|into|from|set in)\s+(?:a |an |the |my |our )?((?:[a-z]+ ){0,2}(?:stadium|school|park|garden|kitchen|"
    r"zoo|farm|beach|space|space station|moon|market|shop|mall|party|wedding|temple|festival|diwali|holi|classroom|playground|"
    r"cricket|football|ipl|movie|cinema|forest|jungle|city|village|train|bus|airport|hospital|library|museum|bakery|circus|ocean|sea|"
    r"mountains?|shimla|delhi|mumbai|kolkata|chennai|bengaluru|goa|kerala|temperature|weather|bank|game|minecraft|pokemon))\b"
)
ABOUT = R(
    r"\b(?:make|set|change|turn|rewrite|put)\s+(?:it|this|that|the (?:problem|question|story))\s+(?:about|to be about|in|into)\s+"
    r"(?:my |a |an |the )?([a-z][a-z ]{2,24}?)(?:\s+(?:please|pls|plz|now))?\s*[.!?]*$"
)
LANGS = {
    "hindi": "Hindi",
    "bengali": "Bengali",
    "bangla": "Bengali",
    "hinglish": "Hinglish",
    "english": "English",
    "marathi": "Marathi",
    "tamil": "Tamil",
    "telugu": "Telugu",
    "kannada": "Kannada",
    "gujarati": "Gujarati",
    "punjabi": "Punjabi",
    "urdu": "Urdu",
    "odia": "Odia",
    "malayalam": "Malayalam",
}

CHANGE_VERB = R(
    r"\b(i want|i'?d like|i wanna|can (you|u) do|change|make|turn|rewrite|replace|redo|swap|switch|use|put|set it|instead|can (the|this|my) (problem|question)( be)?|"
    r"same problem but|same question but|with (bigger|smaller|larger|easier|harder|different))\b"
)
PROBLEM_WORD = R(
    r"\b(problem|question|sum|story|numbers?|it|this|that|tiles?|chairs?|objects?|things?|items?|points?|line|grid|picture|rows?)\b"
)
DRAW_VERB = R(
    r"\b(draw|show|display|picture|paint|colou?r|make (the )?(picture|tiles?|squares?|grid|drawing)|with)\b"
)
BIGGER = R(
    r"\b(bigger|larger|large|big|huge|more digits|higher|harder numbers)\b(?! (font|text|letters))"
)
SMALLER = R(r"\b(smaller|small|tiny|less|lower|easier numbers|little numbers)\b")
SIZE = R(r"(\d{1,3})\s*(?:x|×|\*|by)\s*(\d{1,3})")
ROWS_OF = R(r"(\d{1,3})\s+rows?\s+of\s+(\d{1,3})")
POINT = R(r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)")
NUM = R(r"(?<![\w.])-?\d+(?![\w.])")

CHECK_ANS = R(
    r"^\s*(?:(?:can you )?check (?:my|this) answer|my answer is|is my answer|i got|i think (?:it'?s|the answer is)|the answer is|answer(?: is)?|"
    r"is it|is the answer|it'?s|could it be|maybe|is)\s*[:=]?\s*(-?\d+(?:\.\d+)?|\(\s*-?\d+\s*,\s*-?\d+\s*\))"
    r"(?:\s+(?:correct|right|ok|okay|the answer))?\s*[?.!]*\s*$"
)
BARE_ANS = R(r"^\s*(-?\d+(?:\.\d+)?|\(\s*-?\d+\s*,\s*-?\d+\s*\))\s*$")

FEEL = [
    (
        "bored",
        R(r"\b(i'?m|i am|so|this is|feeling|it'?s) (so |really |very |getting )?(bored|boring)\b"),
    ),
    ("tired", R(r"\b(i'?m|i am|feeling|so) (so |really |very )?(tired|sleepy|exhausted)\b")),
    ("hard", R(r"\b(too hard|very hard|so hard|too difficult|it'?s hard|this is hard)\b")),
]
GAME = R(
    r"\b(make it|turn it into|play) (a |an )?(game|fun game|quiz game)\b|\blet'?s play\b|\bgame\b"
)

# things the app genuinely can't do: (pattern, what to say, what we can do instead)
CANT = [
    (
        R(r"\b(photo|photograph|real picture|real image|camera|selfie)\b"),
        "I can't show real photos",
        "I can draw it for you with tiles, any colour you like. Say *draw it with red flowers*!",
    ),
    (
        R(r"\b(play|put on|sing)\b.{0,15}\b(song|music|tune)\b|\bmusic\b"),
        "I can't play music here",
        "I can read the problem aloud with the 🔊 Voice button at the top.",
    ),
    (
        R(
            r"\b(call|phone|ring|message|text|whatsapp|email)\b.{0,12}\b(my |your )?(mom|mum|mother|dad|father|parents?|teacher|friend)\b"
        ),
        "I can't call or message anyone",
        "Your grown-up can see your progress on the parent card at the end of the mission.",
    ),
    (
        R(
            r"\b(whatsapp|sms|instagram|snapchat|telegram)\b|\b(send|share|text|mail)\b.{0,25}\b(on|to|by|via) (my )?(phone|mobile|email|mail)\b"
        ),
        "I can't send anything to a phone or app",
        "Everything stays right here on this screen, and 📝 My notes keeps a summary.",
    ),
    (
        R(r"\b3d\b|three[- ]d(imensional)?|\bhologram\b"),
        "I can't make 3D models yet",
        "I can draw it flat for you and build it up one row at a time: just say *draw it*.",
    ),
    (
        R(r"\bprint\b"),
        "I can't print from here",
        "Your grown-up can print the page from the browser (Ctrl + P), and 📝 My notes keeps a summary.",
    ),
    (
        R(
            r"\b(save|remember|keep) (this|it|my work|my progress)\b.{0,20}\b(tomorrow|later|next time)\b|\bsave (this|it)\b"
        ),
        "I can't save your work for another day yet",
        "📝 My notes has a summary you can read now, and 💾 Save as video keeps an animation.",
    ),
    (
        R(r"\b(change|make)\b.{0,10}\b(your|the) voice\b|\b(girl|boy|man|woman|lady)'?s? voice\b"),
        "I can't change my voice yet",
        "I can switch the voice off or on with 🔊 Voice, and you can pick a different guide when you start a new mission.",
    ),
    (
        R(r"\b(video call|webcam|see me|watch me)\b"),
        "I can't see you or use a camera",
        "Type or tap 🎤 to talk to me.",
    ),
    (
        R(r"\b(open|go to|search)\b.{0,12}\b(youtube|google|website|internet|instagram)\b"),
        "I can't open other websites",
        "I can explain it here with a picture or an animation.",
    ),
]


# common slips when typing fast: fixed before reading (the original text is kept for everything else)
TYPOS = {
    r"\b(chnage|cahnge|chage|chnge|chang|changr)\b": "change",
    r"\b(probelm|porblem|problme|prblem|prob)\b": "problem",
    r"\b(questoin|qustion|quesiton)\b": "question",
    r"\bu\b": "you",
    r"\b(plz|pls|plese)\b": "please",
    r"\b(nmbers|numebrs|nubmers)\b": "numbers",
    r"\b(wnat|wnt|wanna|watn|wamt|whant)\b": "want",
    r"\b(imgae|imge|imag|immage|iamge|imgage|imaeg)\b": "image",
    r"\b(vaiking|vikng|vikin|vaikings)\b": "viking",
    r"\b(stuk|stcuk|sutck)\b": "stuck",
    r"\b(gvie|giv|gimme)\b": "give",
    # colours typed fast ('erd tiles'): only the common slips, as whole words
    r"\b(erd|rde|rred|reed)\b": "red",
    r"\b(bleu|blu|bule|bluee)\b": "blue",
    r"\b(gren|grean|greeen|gerrn|grren)\b": "green",
    r"\b(yelow|yellw|yelloe|yello)\b": "yellow",
    r"\b(purpel|purpl|puple|perple)\b": "purple",
    r"\b(pnik|pinck)\b": "pink",
    r"\b(ornage|oragne|ornge|orang)\b": "orange",
    r"\b(tils|tilles|tyles)\b": "tiles",
    r"\b(sqaure|sqare|squre|suqare)\b": "square",
}
WHERE = R(
    r"\b(what|which) level\b|\bwhere am i\b|\bhow many (more )?(problems|questions|levels|left)\b|\bhow far\b|\bmy progress\b|"
    r"\bwhat('?s| is) (my|the) (goal|mission)\b"
)
PREV = R(r"\b(previous|last|earlier) (level|topic)\b|\b(go )?back (a|one) level\b|\blevel before\b")
# 'I want to visualize it' (and 'vusualize', 'visualise'), 'show me my problem as a picture', 'draw my problem', 'diagram'
VISUAL = R(
    r"\bv\w{0,4}ali[sz]\w*\b|\bvisual\b|\bdiagram\b|\bpicture (it|this|that|my problem)\b|"
    r"\b(draw|show|see)\b( me)?( it| this| my problem| the problem| my question| the question| my puzzle| the puzzle)\b"
    r"( (as|in|with) (a )?(picture|drawing|diagram))?\s*(please|pls|plz)?\s*[.!?]*\s*$|\b(as|in) a (picture|drawing|diagram)\b"
    r"|^\s*(show|draw|put)( it| me| this)? (it )?on (a|the) (number )?(line|grid|graph)\s*(please|pls)?\s*[.!?]*\s*$"
)
NOT_VISUAL = R(r"\b(how|why|example|another|similar|solve|answer|steps?|video|animation|hint)\b")
# 'give me a square puzzle of 8x8 red', 'another 6x6 one in blue', 'a problem with 12': a NEW problem of the child's own design
WANT_NEW = R(
    r"\b(give|make|create|want|need|send|have|another|new|one more)\b(?:(?!\b(into|to)\b).){0,40}\b(problem|question|puzzle|sum|grid|challenge)\b"
    r"|\b(give|make|send)( me)? (a|an|another|one more)\b.{0,20}\b(square|rectangle|grid)\s*[.!?]*$"
    r"|\b(want|need|like|have|give me|make me|create)\b (a|an|one)\b.{0,14}\b\d{1,2}\s*(x|×|by)\s*\d{1,2}\b.{0,12}\b(square|rectangle|grid|one)\b"
    r"|^\s*(another|one more|a new)\b.{0,25}\bone\b|\b(give|make|send)( me)? (a|an|another)\b.{0,20}\bone\b"
)
# 'add the images in the three numbers', 'put sandwiches in the piles', 'show the pictures inside': the problem's own objects, drawn
ADD_PICS = R(
    r"\b(add|put|show|draw|fill|use|place|insert)\b.{0,40}\b(images?|pictures?|icons?|emojis?|drawings?|pics?)\b"
    r"|\b(add|put|fill|place|insert)\b.{0,40}\b(in|into|inside|on)\b.{0,25}\b(piles?|boxes?|numbers?|tiles?|squares?|cards?|grid)\b"
)
FRESH = R(r"\b(different|other|new|fresh|another set of) numbers\b")


def fix_typos(text: str) -> str:
    for rx, good in TYPOS.items():
        text = re.sub(rx, good, text, flags=re.I)
    return text


@dataclass
class Intent:
    kind: str
    slots: dict[str, Any] = field(default_factory=dict)


def objects_in(text: str) -> list[tuple[str, str, str, str]]:
    """(word found, emoji, plural, singular) for every object named, in the order they appear."""
    found: list[tuple[int, str, str, str, str]] = []
    for rx, e, pl, sg in OBJ_RX:
        for m in rx.finditer(text):
            found.append((m.start(), m.group(0), e, pl, sg))
    found.sort()
    out: list[tuple[str, str, str, str]] = []
    seen: set[str] = set()
    for _, w, e, pl, sg in found:
        if e not in seen:
            seen.add(e)
            out.append((w, e, pl, sg))
    return out


def colour_in(text: str) -> tuple[str, str] | None:
    low = text.lower()
    for name in sorted(COLOURS, key=len, reverse=True):
        if re.search(rf"\b{name}\b", low):
            if name == "orange" and re.search(r"\boranges\b|\borange (fruit|juice)\b", low):
                continue
            return name, COLOURS[name]
    return None


def slots_of(text: str) -> dict[str, Any]:
    """Pulls the details out of a message: sizes (8 by 8), points, numbers, colours, objects, places."""
    t = text.replace("−", "-")
    s: dict[str, Any] = {}
    m = SIZE.search(t) or ROWS_OF.search(t)
    if m:
        s["size"] = (int(m.group(1)), int(m.group(2)))
    p = POINT.search(t)
    if p:
        s["point"] = (int(p.group(1)), int(p.group(2)))
    nums = [int(x) for x in NUM.findall(re.sub(r"[()]", " ", t))]
    if nums:
        s["nums"] = nums
    objs = objects_in(t)
    if objs:
        # 'red balloons with a fairy image' → balloons are counted, the fairy is drawn on each one
        deco = [
            o
            for o in objs
            if re.search(
                rf"\b{re.escape(o[0])}\b\s*(image|picture|sticker|drawing|face|icon|print)s?\b|"
                rf"\b(image|picture|sticker|drawing|icon) of (a |an )?{re.escape(o[0])}\b",
                t,
                re.I,
            )
        ]
        main = [o for o in objs if o not in deco and o[1] not in ("🟦",)] or [
            o for o in objs if o not in deco
        ]
        rep = re.search(r"\b(?:replace|instead of)\s+(?:the\s+)?(\w+)", t, re.I)
        if rep and len(main) > 1:  # 'replace chairs with balloons', 'stars instead of chairs'
            old = rep.group(1).lower()
            main = [
                o
                for o in main
                if not re.fullmatch(r"\w*", old) or not re.match(old[:4], o[0].lower())
            ] or main
        main = [o for o in main if o[1] != "🟦"]  # 'tiles' is the picture itself, not a new object
        if main:
            s["item"] = {"emoji": main[0][1], "plural": main[0][2], "one": main[0][3]}
        if deco:
            s["deco"] = deco[0][1]
    col = colour_in(t)
    if col:
        s["colour"] = {"name": col[0], "hex": col[1]}
    nm = NAMED.search(t)
    if nm:
        s["not_allowed"] = nm.group(1).title()
    pl = ABOUT.search(t) or PLACES.search(t)
    if pl:
        place = pl.group(1).strip()
        if PLACES.search("in " + place) or "about" in t.lower():
            s["place"] = place
            if (
                s.get("item")
                and re.search(rf"\b{s['item']['one'][:4]}", place, re.I)
                and not re.search(r"\babout\b", t, re.I)
            ):
                s.pop("item")  # 'a football stadium' is a place, not footballs
    if BIGGER.search(t) and not SMALLER.search(t):
        s["bigger"] = True
    if SMALLER.search(t) and not BIGGER.search(t):
        s["smaller"] = True
    return s


def read(text: str, ctx: dict[str, Any] | None = None) -> Intent | None:
    """The request's action, if it has a clear one. ctx: {'kind': answer kind, 'on_problem': bool, 'grade': int}."""
    t = fix_typos((text or "").strip())
    low = t.lower()
    ctx = ctx or {}
    if not t:
        return None
    cc = re.search(
        r"\b(concept check|check (my|our) understanding|test (my|our) understanding|do i (really )?understand|"
        r"tricky (questions?|claims?)|counter[- ]?intuitive|spot the (mistake|error)|find the (mistake|error)|"
        r"what'?s wrong (with|in) (this|the) (working|solution)|make (up )?my own (question|example))\b",
        low,
    )
    if cc:
        forms = (
            ["mistake"] * 5
            if re.search(r"spot|find the|wrong", cc.group(0))
            else ["tricky"] * 5
            if re.search(r"tricky|counter", cc.group(0))
            else ["invent"] * 3
            if "my own" in cc.group(0)
            else None
        )
        return Intent("concept_check", {"forms": forms})
    if WHERE.search(t):
        return Intent("where", {})
    if VISUAL.search(t) and not SIZE.search(t) and not POINT.search(t):
        strong = re.search(r"\bv\w{0,4}ali[sz]\w*\b|\bdiagram\b", low)
        blocked = (
            R(r"\b(example|another|similar|video|animation)\b").search(t)
            if strong
            else NOT_VISUAL.search(t)
        )
        sl = slots_of(t)
        if not blocked and not (
            sl.get("colour") or sl.get("deco") or (sl.get("item") and not strong)
        ):
            return Intent("visualize", {"text": t})
    if PREV.search(t):
        return Intent("prev", {})
    m = CHECK_ANS.match(t) or (BARE_ANS.match(t) if ctx.get("on_problem") else None)
    if m:
        return Intent("answer", {"value": m.group(1)})
    for kind, rx in FEEL:
        if rx.search(t):
            return Intent("feeling", {"feeling": kind})
    for rx, cant, instead in CANT:
        if rx.search(t):
            return Intent("cant", {"cant": cant, "instead": instead})
    lm = re.search(
        r"\b(?:in|into|using)\s+("
        + "|".join(LANGS)
        + r")\b|\b("
        + "|".join(LANGS)
        + r")\s+(?:me|please|mein|me samjhao)\b",
        low,
    )
    if lm and re.search(
        r"\b(explain|tell|say|teach|speak|talk|write|translate|samjhao|batao|bolo|in)\b", low
    ):
        return Intent("language", {"lang": LANGS[(lm.group(1) or lm.group(2))]})
    if GAME.search(t) and not re.search(r"\b(game score|in a game|game show)\b", low):
        return Intent("game", {})
    s = slots_of(t)
    looks = {k: s[k] for k in ("colour", "deco") if k in s}
    content_slots = {
        k: s[k] for k in ("size", "point", "nums", "item", "place", "bigger", "smaller") if k in s
    }
    new_one = (
        re.search(
            r"\b(give|make|create|write|set) me (a|an|another|one)\b|\b(a|an|another|new) (problem|question|puzzle|sum)\b",
            low,
        )
        and not re.search(
            r"\b(the|this|my) (problem|question|sum)\b|\bchange\b|\binstead\b|\breplace\b", low
        )
        or re.search(r"\b(options?|choices?|mcq|quiz|test me)\b", low)
    )
    specs = {k: s[k] for k in ("size", "point", "nums", "colour", "item") if k in s}
    if (
        WANT_NEW.search(t)
        and (
            s.get("size")
            or s.get("point")
            or (specs and (s.get("nums") or s.get("colour") or s.get("item")))
        )
        and not re.search(r"\b(example|list|explain|why|how)\b", low)
        and not re.search(r"\b(options?|choices?|mcq|quiz)\b", low)
        and not re.search(
            r"\b(grow|grows|growing|turn|into|rectangle to|tiles? to|root|side of)\b|√", low
        )
    ):  # named puzzles keep their route
        return Intent(
            "change", {**s, "new_one": True}
        )  # 'give me a square puzzle of 8x8 red': their own new problem, made to order
    if ADD_PICS.search(t) and not s.get("size") and not s.get("point"):
        return Intent(
            "look", {**s, "own_items": True}
        )  # draw the problem's own objects (or the ones named) on the picture
    if (
        CHANGE_VERB.search(t)
        and content_slots
        and not new_one
        and (PROBLEM_WORD.search(t) or len(t.split()) <= 5)
    ):
        return Intent("change", s)  # 'use 15 instead', 'change the point to (4, -2)'
    if FRESH.search(t) and not new_one:
        return Intent("change", {**s, "fresh": True})  # 'same question with different numbers'
    if re.search(r"^\s*(put|set|make) it (in|at|about)\b", low) and s.get("place"):
        return Intent("change", s)
    if (
        (CHANGE_VERB.search(t) or re.search(r"^\s*(colou?r|paint) (it|them|the)\b", low))
        and looks
        and not content_slots
    ):
        return Intent("look", s)  # 'make the tiles blue', 'make the picture purple'
    explicit_draw = re.search(
        r"\b(draw|show|display|paint|plot|mark|picture|drawing|see|visuali[sz]e)\b", low
    ) or re.search(
        r"\b(not|no|except|other than|instead of|apart from|without|about|different)\b", low
    )  # (those go their own way)
    asks_info = re.search(r"\b(example|how|why|explain|what|which)\b", low)
    if (
        (s.get("size") or s.get("nums") or s.get("bigger") or s.get("smaller"))
        and (s.get("item") or looks)
        and not explicit_draw
        and not asks_info
    ):
        return Intent(
            "change", s
        )  # '8 by 8 with red balloons please', 'make a 6x6 square of blue stars'
    if (
        re.search(r"\b(same|this|my) (problem|question|one|sum)\b", low)
        and (s.get("item") or looks)
        and not content_slots.get("size")
        and not s.get("nums")
        and not explicit_draw
    ):
        return Intent(
            "change", {k: v for k, v in s.items() if k in ("item", "colour", "deco", "place")}
        )  # 'same problem with red balloons'
    if (
        (s.get("item") or looks)
        and len(t.split()) <= 4
        and not explicit_draw
        and not asks_info
        and not content_slots.get("size")
        and not s.get("nums")
        and not s.get("place")
        and re.fullmatch(r"[\w\s,'!.-]+", t)
    ):
        return Intent("change", s)  # just 'red balloons': restyle the problem on screen
    if (
        re.search(r"\b(draw|show|display|paint|plot|mark)\b", low)
        and (s.get("size") or s.get("point"))
        and not s.get("place")
        and not re.search(r"\b(example|how|why|explain)\b", low)
    ):
        return Intent("draw", s)  # 'show me 7 rows of 7 hearts', 'show (3, -2) on the grid'
    if (
        re.search(r"\b(draw|show|display|paint|picture)\b", low)
        and (looks or s.get("item"))
        and not s.get("place")
    ):
        return Intent("draw", s)  # 'draw it with red balloons', 'show 5 by 5 with flowers'
    if re.search(r"\b(easier|simpler|easy one|less hard)\b", low):
        return Intent("easier", s)
    if re.search(r"\b(word problem|story problem|real[- ]life problem|word question)\b", low):
        return Intent("word_problem", s)
    sev = re.search(
        r"\b(add|adding|sum|plus|total)\b.{0,25}\b(three|four|five|3|4|5)\b.{0,12}\bnegatives?\b|"
        r"\b(three|four|five|3|4|5)\s+negative (numbers|integers)\b",
        low,
    )  # two negatives: the explainers handle it
    if sev and not re.search(r"\b(multipl\w*|times|product|divid\w*|square)\b", low):
        word = next(
            g
            for g in sev.groups()
            if g and g not in ("add", "adding", "sum", "plus", "total", "numbers", "integers")
        )
        k = {"two": 2, "three": 3, "four": 4, "five": 5}.get(
            word, int(word) if word.isdigit() else 3
        )
        return Intent(
            "several_negatives", {"k": k}
        )  # 'another example adding three negative numbers'
    if "example" in low and re.search(r"\b(bigger|larger|smaller|harder|easier)\b", low):
        return None  # 'another example with bigger numbers': a worked example, not a change
    if re.search(r"\b(bigger|larger|harder) numbers?\b|\bnumbers? (bigger|larger)\b", low):
        return Intent("change", {**s, "bigger": True})
    if re.search(r"\b(smaller|easier) numbers?\b|\bnumbers? (smaller|easier)\b", low):
        return Intent("change", {**s, "smaller": True})
    if re.search(
        r"\bdeta?i?e?l(ed)?\b.{0,20}\btheory\b|\btheory\b.{0,20}\b(in detail|detailed)\b|\b(full|in-depth|in depth) theory\b",
        low,
    ):
        return Intent(
            "theory", {"detailed": True}
        )  # 'more theory' itself steps through the layers (the theory route)
    if re.search(r"\bdraw (a |the )?number line\b|\bshow (me )?(a |the )?number line\b", low):
        return Intent("draw", {**s, "number_line": True})
    if re.search(r"\b(start again|start over|restart|from the beginning)\b", low):
        return Intent("restart", {})
    return None
