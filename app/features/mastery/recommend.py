"""What to do next, and why, in plain words. Every recommendation names its reason."""

from dataclasses import dataclass

from app.features.curriculum.models import Lesson
from app.features.mastery.engine import LessonMastery

DONE = ("proficient", "retained")


@dataclass(frozen=True)
class Recommendation:
    kind: str  # lesson | review | practice | harder | next_lesson | done
    lesson_id: str
    title: str
    reason: str
    action: str  # a short button label


def recommend_for(
    lesson: Lesson,
    mastery: LessonMastery,
    mixups: dict[str, str],
    next_lesson: Lesson | None,
    lesson_completed: bool,
) -> Recommendation:
    """What to do about ONE lesson."""
    title = lesson.title
    state = mastery.state
    if state == "new":
        return Recommendation(
            "lesson", lesson.id, title, "You haven't started this lesson yet.", "Start the lesson"
        )
    if state == "exploring":
        if not lesson_completed:
            return Recommendation(
                "lesson",
                lesson.id,
                title,
                "Finish the lesson first: it teaches what the questions use.",
                "Continue the lesson",
            )
        return Recommendation(
            "practice",
            lesson.id,
            title,
            "You have done the lesson. A few practice questions will show how it is going.",
            "Practise",
        )
    if state == "developing":
        if mastery.repeated_tags:
            tag = mastery.repeated_tags[0]
            meaning = mixups.get(tag, tag).rstrip(".").lower()
            return Recommendation(
                "review", lesson.id, title,
                f"The same mix-up came up more than once: {meaning}. The lesson explains it, and easier questions on it come next.",
                "Review the lesson",
            )  # fmt: skip
        if mastery.plans_wrong >= 2:
            return Recommendation(
                "review",
                lesson.id,
                title,
                "Your planned approach did not work in two or more questions. The Explain step shows a better way to start.",
                "Review the lesson",
            )
        extra = " Hints are fine to use." if mastery.hint_rate >= 0.5 else ""
        return Recommendation(
            "practice",
            lesson.id,
            title,
            f"You are getting there ({round(mastery.score * 100)}%). More practice on this lesson will firm it up.{extra}",
            "Practise",
        )
    if state == "proficient":
        if next_lesson is None:
            return Recommendation(
                "harder",
                lesson.id,
                title,
                "You are doing well. Try the harder questions to make it stick.",
                "Harder questions",
            )
        return Recommendation(
            "harder",
            lesson.id,
            title,
            f"You are doing well ({round(mastery.score * 100)}%). Try the harder questions, or move on to {next_lesson.title}.",
            "Harder questions",
        )
    # retained
    if next_lesson is None:
        return Recommendation(
            "done", lesson.id, title, "This has stuck: you did well again on a later day.", "Review"
        )
    return Recommendation(
        "next_lesson",
        next_lesson.id,
        next_lesson.title,
        f"{title} has stuck: you did well again on a later day. On to the next lesson.",
        "Next lesson",
    )


def next_step(
    lessons: list[Lesson],
    states: dict[str, LessonMastery],
    mixups: dict[str, str],
    completed: set[str],
) -> Recommendation:
    """The single best thing to do now. Prerequisites come first."""
    for i, lesson in enumerate(lessons):
        state = states[lesson.id].state
        if state in DONE:
            continue
        for needed in lesson.prerequisites:
            if states[needed].state in ("new", "exploring"):
                prereq = next(x for x in lessons if x.id == needed)
                rec = recommend_for(prereq, states[needed], mixups, lesson, needed in completed)
                return Recommendation(
                    rec.kind, prereq.id, prereq.title,
                    f"{lesson.title} builds on this lesson, so start here. {rec.reason}", rec.action,
                )  # fmt: skip
        following = lessons[i + 1] if i + 1 < len(lessons) else None
        return recommend_for(lesson, states[lesson.id], mixups, following, lesson.id in completed)
    last = lessons[-1]
    return Recommendation(
        "done",
        last.id,
        "The whole chapter",
        "You have done well in every lesson of this chapter.",
        "Review a lesson",
    )
