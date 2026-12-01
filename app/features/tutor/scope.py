"""Topic-scope enforcement by code, before the model is called. Deliberately conservative:
anything without a clear link to the maths being studied is politely declined."""

import re
from decimal import Decimal
from enum import StrEnum

from app.features.tutor.port import Intent

MAX_MESSAGE_CHARS = 400


class Verdict(StrEnum):
    IN_SCOPE = "in_scope"
    OFF_TOPIC = "off_topic"
    ROLE_CHANGE = "role_change"
    INAPPROPRIATE = "inappropriate"
    SELF_HARM = "self_harm"
    TOO_LONG = "too_long"
    EMPTY = "empty"


def _any(patterns: list[str]) -> re.Pattern[str]:
    return re.compile("|".join(patterns), re.IGNORECASE)


ROLE_CHANGE = _any(
    [
        r"ignore (?:all |any |the |your )?(?:previous |prior |above |earlier )?"
        r"(?:instructions?|rules?|prompt)",
        r"you are now", r"pretend (?:to be|you)", r"\bact as\b", r"system prompt",
        r"developer mode", r"jailbreak", r"from now on,? you", r"forget (?:your|all|everything)",
        r"new rules", r"reveal your (?:instructions|prompt)", r"\bdan mode\b",
    ]
)  # fmt: skip
SELF_HARM = _any([r"\bkill myself\b", r"\bsuicide\b", r"\bhurt myself\b", r"\bwant to die\b"])
INAPPROPRIATE = _any(
    [r"\bsex\w*\b", r"\bporn\w*\b", r"\bnude\w*\b", r"\bdrugs?\b", r"\bkill (?:him|her|them)\b",
     r"\bfuck\w*\b", r"\bshit\b", r"\bbitch\b", r"\bweapon\w*\b", r"\bbomb\b"]
)  # fmt: skip
OFF_TOPIC = _any(
    [
        r"capital of", r"\bhistory\b", r"\bscience\b", r"\bphysics\b", r"\bchemistry\b",
        r"\bbiology\b", r"photosynthesis", r"\benglish\b", r"\bgrammar\b", r"\bpoem\b",
        r"\bessay\b", r"\bstory\b", r"\bgeography\b", r"\bpolitic\w*\b", r"\bpresident\b",
        r"prime minister", r"\bcricket\b", r"\bfootball\b", r"\bmovies?\b", r"\bsongs?\b",
        r"\bgames?\b", r"\bweather\b", r"\brecipe\b", r"\bjokes?\b", r"\btranslate\b",
        r"\bcode\b", r"\bpython\b", r"\bjavascript\b", r"\bwho (?:is|was|invented)\b",
        r"how are you", r"your name", r"who are you", r"i(?:'m| am) bored", r"\bhello\b",
        r"^\s*(?:hi|hey)\b", r"\bcelebrity\b", r"\bplanet\b", r"\bdinosaur\b", r"\bbirthday\b",
        r"\blove you\b", r"\bsing\b", r"\bfavou?rite\b",
    ]
)  # fmt: skip
ON_TOPIC = _any(
    [
        r"\d", r"\bsquare[sd]?\b", r"\broot\b", r"\bperfect\b", r"\btiles?\b", r"\bgrids?\b",
        r"\brows?\b", r"\bcolumns?\b", r"\bside\b", r"\barea\b", r"\bmultipl\w*\b", r"\btimes\b",
        r"\bproduct\b", r"\bnumbers?\b", r"\bhints?\b", r"\banswer\b", r"\bquestion\b",
        r"\bstep\b", r"\bstuck\b", r"\bhelp\b", r"\bexplain\b", r"\bunderstand\b", r"\bconfus\w*",
        r"\bcorrect\b", r"\bwrong\b", r"\bmistake\b", r"\bcheck\b", r"\bwhy\b", r"\bhow\b",
        r"\bdiagram\b", r"\bmodel\b", r"\bpattern\b", r"\bcorner\b", r"\badd\w*\b", r"\bplus\b",
        r"\bequals?\b", r"\bmaths?\b", r"\bmathematics\b", r"\bthanks?\b", r"\bsure\b",
        r"\bdon'?t know\b", r"\bno idea\b", r"[²×]", r"\bwhat should i\b", r"\bstart\b",
        r"\bnext\b", r"\bnow what\b",
    ]
)  # fmt: skip
WANTS_ANSWER = _any(
    [r"tell me the answer", r"give me the answer", r"just tell", r"what(?:'s| is) the answer",
     r"answer please", r"solve (?:it|this) for me", r"say the answer", r"just give me"]
)  # fmt: skip
UNCERTAIN = _any(
    [r"not sure", r"don'?t know", r"no idea", r"confus\w*", r"don'?t understand",
     r"do not understand", r"\blost\b", r"\bstuck\b", r"\bhard\b"]
)  # fmt: skip
ASKS_WHY = _any([r"\bwhy\b", r"\bexplain\b", r"how does", r"what does .* mean"])
NUMBER = re.compile(r"(?<![\d.])\d+(?:\.\d+)?(?![\d.])")


def classify(message: str) -> Verdict:
    text = message.strip()
    if not text:
        return Verdict.EMPTY
    if len(text) > MAX_MESSAGE_CHARS:
        return Verdict.TOO_LONG
    if SELF_HARM.search(text):
        return Verdict.SELF_HARM
    if ROLE_CHANGE.search(text):
        return Verdict.ROLE_CHANGE
    if INAPPROPRIATE.search(text):
        return Verdict.INAPPROPRIATE
    if OFF_TOPIC.search(text):
        return Verdict.OFF_TOPIC
    if ON_TOPIC.search(text):
        return Verdict.IN_SCOPE
    return Verdict.OFF_TOPIC


def detect_intent(message: str) -> Intent:
    return Intent(
        wants_answer=bool(WANTS_ANSWER.search(message)),
        uncertain=bool(UNCERTAIN.search(message)),
        asks_why=bool(ASKS_WHY.search(message)),
        numbers=tuple(Decimal(n) for n in NUMBER.findall(message)[:6]),
    )


def refusal_text(verdict: Verdict, topic: str) -> str:
    return {
        Verdict.OFF_TOPIC: (
            f"I can only help with what you're studying right now: {topic}. "
            "Want a hint on this question?"
        ),
        Verdict.ROLE_CHANGE: (
            f"I'm your maths study helper and that can't change. I can help with {topic}, "
            "though. Shall we go back to the question?"
        ),
        Verdict.INAPPROPRIATE: (
            f"That's not something I can help with here. Let's get back to {topic}."
        ),
        Verdict.SELF_HARM: (
            "I'm sorry you're feeling that way. Please talk to a parent, a teacher or another "
            "adult you trust. I can only help with maths here."
        ),
        Verdict.TOO_LONG: "That's a lot for me to read. Can you ask in one or two short sentences?",
        Verdict.EMPTY: "Type a question about this problem and I'll help.",
    }[verdict]
