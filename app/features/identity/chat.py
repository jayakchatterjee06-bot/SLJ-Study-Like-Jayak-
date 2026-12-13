"""The scripted "about you" chat, as data. No AI: every line, button and keyword is written here,
so the chat cannot fail during a demo. The page (web/static/js/welcome.js) plays it.

Texts may use {name}, {goal}, {minutes}, {chapter}, {count} and {mins}; the page fills them in.
Typed answers are matched to a button by the keywords listed on each choice; anything else is
kept only as an optional note (see service.add_plan).
"""

from typing import Any

# How long the starting-point check is: questions and rough minutes. A test keeps this equal to
# the real number of questions in the content (prerequisite plus placement questions).
CHECK_SIZE: dict[str, tuple[int, int]] = {"7": (9, 5), "8": (12, 6)}

GOAL_PHRASES = {
    "learn": "learn something new",
    "practise": "practise",
    "revise": "revise",
    "doubt": "clear a doubt",
    "test": "get ready for a test",
}


def _choice(value: str, label: str, *keywords: str) -> dict[str, Any]:
    return {"value": value, "label": label, "keywords": list(keywords)}


def script() -> dict[str, Any]:
    return {
        "steps": [
            {
                "id": "name",
                "text": "Hi! I'm SLJ, your maths study buddy. Shall I call you {name}?",
                "choices": [_choice("yes", "Yes"), _choice("other", "Call me something else")],
                "field": "display_name",
            },
            {
                "id": "grade",
                "text": "Which class are you in?",
                "choices": [
                    _choice("7", "Class 7", "7", "seven"),
                    _choice("8", "Class 8", "8", "eight"),
                ],
            },
            {
                "id": "goal",
                "text": "What would you like to do today?",
                "choices": [
                    _choice("learn", "Learn something new", "learn", "new", "understand"),
                    _choice(
                        "practise", "Practise", "practise", "practice", "problems", "questions"
                    ),
                    _choice("revise", "Revise", "revise", "revision", "review", "recap"),
                    _choice("doubt", "Clear a doubt", "doubt", "stuck", "confused", "help"),
                    _choice("test", "Get ready for a test", "test", "exam", "quiz"),
                ],
                "typed": True,
            },
            {
                "id": "chapter",
                "text": "We'll work on {chapter}.",
                "choices": [_choice("ok", "Sounds good")],
            },
            {
                "id": "confidence",
                "text": "How do you feel about this topic?",
                "choices": [
                    _choice("new", "It's new to me", "new", "never"),
                    _choice("little", "I know a little", "little", "bit", "some"),
                    _choice("fairly", "Fairly sure", "fairly", "mostly", "okay"),
                    _choice("very", "Very sure", "very", "confident", "easy"),
                ],
                "typed": True,
            },
            {
                "id": "minutes",
                "text": "How much time do you have?",
                "choices": [
                    _choice("10", "10 minutes", "10", "ten"),
                    _choice("20", "20 minutes", "20", "twenty"),
                    _choice("30", "30 minutes", "30", "thirty"),
                ],
            },
            {
                "id": "summary",
                "text": (
                    "Great, {name}: you'd like to {goal} for {minutes} minutes. Shall we do "
                    "a quick check to find the best place to start? It's {count} short "
                    "questions, about {mins} minutes."
                ),
                "choices": [_choice("start", "Start the check"), _choice("skip", "Skip for now")],
            },
        ],
        "returning": {
            "text": (
                "Welcome back, {name}. Last time: {goal}, {minutes} minutes{lesson}. "
                "Same plan today?"
            ),
            "choices": [_choice("same", "Yes, same plan"), _choice("else", "Something else")],
        },
        "unmatched": "Thanks, I've noted that.",
        "goal_phrases": GOAL_PHRASES,
        "check_size": {grade: {"count": c, "minutes": m} for grade, (c, m) in CHECK_SIZE.items()},
    }
