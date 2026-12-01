"""The mastery rules, as plain numbers anyone can read and change.

Mastery of a lesson is judged from several signals together (accuracy on the first try, hints
used, repeated mix-ups) over a window of recent questions. No single answer can move a learner
between states: leaving "exploring" needs several questions, becoming "proficient" needs many
good ones, and going back down needs a clear drop (a gap between the two thresholds below).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class MasteryConfig:
    # A question's score: how independently it was answered.
    score_first_try_no_hints: float = 1.0
    score_first_try_with_hints: float = 0.7
    score_correct_after_retry: float = 0.4
    score_not_solved: float = 0.0

    window: int = 10  # how many recent questions count
    recency: float = 0.9  # each older question counts this much less than the next
    min_items_to_leave_exploring: int = 4
    proficient_score: float = 0.8
    proficient_min_items: int = 6  # distinct questions
    demote_below: float = 0.65  # lower than proficient_score on purpose (hysteresis)
    repeat_window: int = 8
    repeat_count: int = 2  # the same mix-up this many times counts as a pattern
    retained_gap_days: int = 1  # proficient again on a later day
    retained_item_score: float = 0.7  # ...and the question that shows it must itself go well
    hint_heavy_rate: float = 0.5  # on average one hint every two questions
    plan_window: int = 6  # recent thinking-prompt choices that count


DEFAULT_CONFIG = MasteryConfig()

STATES = ("new", "exploring", "developing", "proficient", "retained")
