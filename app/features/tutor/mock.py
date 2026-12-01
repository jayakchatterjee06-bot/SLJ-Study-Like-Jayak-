"""Demo tutor: scripted, context-aware replies. It is NOT an AI and the UI labels it so.
Replies are built from the real item, hints and attempt history, and never state the answer."""

from typing import Literal

from app.features.practice.checker import check_answer
from app.features.tutor.port import AdapterReply, ApproachFeedback, Intent, TutorContext


class MockAdapter:
    mode: Literal["demo", "ai"] = "demo"

    def reply(self, message: str, intent: Intent, ctx: TutorContext) -> AdapterReply:
        text = self._text(message, intent, ctx)
        lowered = text.lower()
        if ctx.learner_state in ("exploring", "developing"):
            if "step" not in lowered:
                text += " Take it one small step at a time."
        elif ctx.learner_state in ("proficient", "retained"):
            # Do not ask "why" twice: only add it if the reply has not already asked.
            if "why" not in lowered and "how did you" not in lowered:
                text += " And can you say why it works?"
        return AdapterReply(text)

    def in_scope(self, message: str, ctx: TutorContext) -> bool:
        return False  # the demo tutor cannot judge unclear messages, so it stays careful

    def evaluate_approach(self, text: str, ctx: TutorContext) -> ApproachFeedback | None:
        return None  # typed approaches need the AI tutor; tap choices are authored

    @staticmethod
    def _is_squares(ctx: TutorContext) -> bool:
        """The square-grid picture belongs to the squares lesson only."""
        lesson = ctx.lesson_id or (ctx.item.group if ctx.item else "")
        return lesson in ("", "squares")

    @staticmethod
    def _grid_question(ctx: TutorContext) -> str:
        """A guiding question. The square-grid picture is only used for the squares lesson;
        other lessons get a question about the idea of the lesson itself."""
        if not MockAdapter._is_squares(ctx):
            return (
                f"Look at what the question asks for. Which idea from {ctx.topic} could you "
                "use for the first step?"
            )
        n = ctx.item.focus_n if ctx.item and ctx.item.focus_n else (ctx.current_n or 4)
        return (
            f"Picture a square grid with {n} rows and {n} tiles in each row. "
            "How could you count all the tiles without counting them one by one?"
        )

    def _next_hint(self, ctx: TutorContext) -> str | None:
        if ctx.item is None:
            return None
        index = min(ctx.hints_used, len(ctx.item.hints) - 1)
        return ctx.item.hints[index]

    def _text(self, message: str, intent: Intent, ctx: TutorContext) -> str:
        item = ctx.item
        lowered = message.lower()
        if "thank" in lowered:
            return "You're welcome. Ready for the next step?"
        if ctx.notes and (
            intent.asks_why
            or "?" in message
            or lowered.split()[0:1] in (["how"], ["what"], ["can"])
        ):
            follow = "Try it on the question you are working on. What do you notice?"
            return f"{ctx.notes[0].text} {follow}"
        if intent.wants_answer and not ctx.answer_allowed:
            hint = self._next_hint(ctx)
            lead = "I won't just hand over the answer, but I'll help you get there."
            return f"{lead} {hint}" if hint else f"{lead} {self._grid_question(ctx)}"
        if (
            item is not None
            and item.type == "numeric"
            and intent.numbers
            and not ctx.answer_allowed
        ):
            results = [check_answer(item, str(n)) for n in intent.numbers]
            known = next((r for r in results if r.misconception_tags), None)
            if known is not None:
                return f"{known.feedback} What would you change?"
            # The tutor is not the checker: it never says whether a number is right. The answer
            # box does that, and it treats every question the same way.
            return (
                "Type it in the answer box and press Check. Before you do, how did you get "
                "that number?"
            )
        if intent.uncertain:
            return (
                f"That's okay, a lot of people feel that way at first. {self._grid_question(ctx)}"
            )
        if intent.asks_why:
            if self._is_squares(ctx):
                return f"{ctx.mental_model} Where do you see that in the grid?"
            idea = item.idea if item is not None and item.idea else ctx.objective
            return f"{idea} Where do you see that in the question?"
        failed = [a for a in ctx.recent_attempts if not a.correct]
        if failed and failed[-1].misconception_tags and item is not None:
            check = (
                "check what the small 2 in a square means"
                if item.group == "squares"
                else "go back over each step of your working"
            )
            return f"Looking at your last try, {check}. {self._grid_question(ctx)}"
        hint = self._next_hint(ctx)
        if hint:
            return f"Let's think about it together. {hint}"
        return self._grid_question(ctx)
