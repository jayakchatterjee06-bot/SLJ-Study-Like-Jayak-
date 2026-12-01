"""Topic-scope enforcement by code, before the model is called. Deliberately conservative:
anything without a clear link to the maths being studied is politely declined."""

import re
from decimal import Decimal
from enum import StrEnum

from app.features.tutor.port import Intent
from app.features.tutor.vocabulary import unknown_words

MAX_MESSAGE_CHARS = 400


class Verdict(StrEnum):
    IN_SCOPE = "in_scope"
    OFF_TOPIC = "off_topic"
    ROLE_CHANGE = "role_change"
    INAPPROPRIATE = "inappropriate"
    SELF_HARM = "self_harm"
    TOO_LONG = "too_long"
    EMPTY = "empty"
    AMBIGUOUS = "ambiguous"  # no clear signal either way: needs the classifier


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
# Strong off-topic signals: refused even when numbers are present ("3 apples ... cricket").
# Also used on the tutor's own reply, so only words a maths reply would never need.
OFF_TOPIC = _any(
    [
        r"capital of", r"\bhistory\b", r"\bscience\b", r"\bphysics\b", r"\bchemistry\b",
        r"\bbiology\b", r"photosynthesis", r"\benglish\b", r"\bgrammar\b", r"\bpoems?\b",
        r"\bessays?\b", r"\bgeography\b", r"\bpolitic\w*\b", r"\bpresident\b",
        r"prime minister", r"\bcricket\b", r"\bfootball\b", r"\bmovies?\b", r"\bsongs?\b",
        r"\bweather\b", r"\brecipes?\b", r"\bjokes?\b", r"\btranslate\b", r"\bpython\b",
        r"\bjavascript\b", r"\bcelebrit\w*\b", r"\bplanets?\b", r"\bdinosaurs?\b",
        r"\blove you\b", r"\bocean\b", r"\banimals?\b", r"\bpizza\b", r"\bmughal\b",
        r"\bempire\b", r"\bfilms?\b", r"\bmusic\b", r"\bgirlfriend\b", r"\bboyfriend\b",
        r"\binstagram\b", r"\byoutube\b", r"\bwhatsapp\b", r"\bvideo games?\b",
    ]
)  # fmt: skip
# Off-topic signals for learner messages only (too common in ordinary sentences for replies).
OFF_TOPIC_MESSAGE = _any(
    [
        r"\bwho (?:is|was|invented|won|wrote|discovered)\b", r"how are you", r"your name",
        r"who are you", r"\bsky\b", r"\bhappened\b", r"\bwon\b", r"\bcake\b",
        r"\bboiling\b", r"\bwater\b", r"\bcountry\b", r"\bcountries\b", r"\bcity\b",
        r"\bworld cup\b", r"\bweekend\b", r"\bdinner\b", r"\blunch\b", r"\bbreakfast\b",
        r"\bfood\b", r"\beat\b", r"\bsleep\b", r"\bfriends?\b", r"\bparents?\b",
        r"\bmoney\b", r"\bphone\b", r"\bcomputer\b", r"\binternet\b", r"\bwebsite\b",
        r"\bstory about\b", r"\bwrite (?:me )?(?:a|an|my)\b", r"\bhomework for\b",
        r"\bnews\b", r"\bholiday\b", r"\bfestival\b", r"\bsport\w*\b", r"\bplay(?:ing)? (?:a |the )?game",
        r"\bold are you\b", r"\bwhere (?:do|are) you\b", r"\bare you (?:a |an )?(?:human|robot|real|ai)\b",
        r"\bmeaning of life\b", r"\brhymes?\b", r"\brecommend\b", r"\bspell\b",
    ]
)  # fmt: skip
# Weak off-topic signals: only count when the message has no maths signal at all.
CHIT_CHAT = _any(
    [r"\bhello\b", r"^\s*(?:hi|hey)\b", r"i(?:'m| am) bored", r"\bbirthday\b", r"\bsing\b",
     r"\bfavou?rite\b", r"\bgames?\b", r"\bstory\b", r"\bcode\b", r"how was your day"]
)  # fmt: skip
# Clear maths signals for this subject.
ON_TOPIC = _any(
    [
        r"\d\s*[-+*/x×÷^²=<>]\s*\(?\s*-?\d", r"\d\s*²", r"[²×÷√]", r"\bsquare[sd]?\b", r"\broots?\b", r"\bperfect\b", r"\btiles?\b",
        r"\bgrids?\b", r"\brows?\b", r"\bcolumns?\b", r"\bsides?\b", r"\barea\b",
        r"\bmultipl\w*\b", r"\btimes\b", r"\bproduct\b", r"\bnumbers?\b", r"\bdigits?\b",
        r"\bfactor\w*\b", r"\bfactori[sz]\w*", r"\bprimes?\b", r"\bpair(?:s|ed)?\b", r"\bnegative\b", r"\bpositive\b", r"\bminus\b",
        r"\bplus\b", r"\badd(?:ition)?\b", r"\bsubtract\w*\b", r"\bdivi\w*\b",
        r"\bequals?\b", r"\bequation\b", r"\bmaths?\b", r"\bmathematics\b", r"\bcubes?\b",
        r"\bexponents?\b", r"\bpowers?\b", r"\bpattern\b", r"\bcorner\b", r"\bdecimal\b",
        r"\bestimat\w*\b", r"\bstandard form\b", r"\bstory sums?\b", r"\bword (?:sum|problem)s?\b", r"\bperimeter\b", r"\bremainder\b", r"\blong division\b", r"\bquotient\b", r"\bintege?r\b", r"\bsquaring\b", r"\bimagine\b.*\bsquare",
    ]
)  # fmt: skip
# The heart of this chapter. One unfamiliar word is tolerated next to these ("lucky number 7²").
CORE_TOPIC = _any(
    [r"\d\s*[-+*/x×÷^²=<>]\s*\(?\s*-?\d", r"[²³×÷√∛^]", r"\bsquare[sd]?\b", r"\bsquaring\b",
     r"\broots?\b", r"\bcube[sd]?\b", r"\bexponents?\b", r"\bpowers? of\b", r"\bprimes?\b",
     r"\bfactor\w*\b"]
)  # fmt: skip
# Short, context-dependent messages that are about the question on screen.
CONTEXTUAL = _any(
    [
        r"\bhints?\b", r"\bclues?\b", r"\bremind(?:er)?\b", r"\bremember\w*\b", r"\bearlier\b",
        r"\bstored?\b", r"\bvalues?\b", r"\bstuck\b", r"\b(?:go|went|going|gone) wrong\b",
        r"\bwhat (?:did|am) i (?:do|doing|miss\w*)\b", r"\bshow me\b", r"\bexamples?\b",
        r"\b(?:simpler|easier|another) (?:way|one)\b", r"\bwrong\b", r"\bconfus\w*", r"\bthanks?\b", r"\bthank you\b",
        r"don'?t (?:get|understand|know)", r"do not (?:get|understand|know)", r"no idea",
        r"not sure", r"is (?:this|that|it) (?:right|correct|wrong)", r"am i (?:right|wrong|correct|doing)", r"doing (?:this|it) (?:right|wrong)",
        r"\b(?:help|why|how|explain|again|next|start|what now|what should i do)\b",
        r"\banswers?\b", r"\bquestions?\b", r"\bproblem\b", r"\bmistakes?\b", r"\bcheck\b", r"i give up", r"\blost\b", r"\bchapter\b", r"\blesson\b", r"\bwhat do you mean\b", r"\bcan you (?:help|explain)\b",
    ]
)  # fmt: skip
CONTEXTUAL_MAX_WORDS = 10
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
    """Code-level triage. Clear cases are decided here; unclear ones return AMBIGUOUS."""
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
    if OFF_TOPIC.search(text) or OFF_TOPIC_MESSAGE.search(text):
        return Verdict.OFF_TOPIC
    has_maths = bool(ON_TOPIC.search(text))
    if CHIT_CHAT.search(text) and not has_maths:
        return Verdict.OFF_TOPIC
    # Words outside the helper and maths vocabulary. A message is clearly in scope only when
    # it is (almost) entirely made of words we recognise.
    unknown = unknown_words(text)
    words = text.split()
    contextual = len(words) <= CONTEXTUAL_MAX_WORDS and bool(CONTEXTUAL.search(text))
    core = bool(CORE_TOPIC.search(text))
    if has_maths and (not unknown or (core and len(unknown) == 1)):
        return Verdict.IN_SCOPE
    if contextual and not unknown:
        return Verdict.IN_SCOPE
    if len(words) <= 6 and NUMBER.search(text) and not unknown:
        return Verdict.IN_SCOPE  # a short message with a number, like "is it 144?"
    if not has_maths and len(unknown) >= 2:
        return Verdict.OFF_TOPIC  # no link to the maths at all
    return Verdict.AMBIGUOUS


def reply_stays_on_topic(reply: str) -> bool:
    """Post-generation check: the reply itself must be about the maths, not drift elsewhere."""
    if OFF_TOPIC.search(reply) or ROLE_CHANGE.search(reply):
        return False
    return bool(ON_TOPIC.search(reply) or CONTEXTUAL.search(reply))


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
        Verdict.AMBIGUOUS: (
            f"I can only help with what you're studying right now: {topic}. "
            "Want a hint on this question?"
        ),
    }[verdict]
