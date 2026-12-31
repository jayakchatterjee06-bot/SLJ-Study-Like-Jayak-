"""v54 thinking-path coaching: BEFORE the child answers, ask how they plan to solve it, then respond to the plan.

Each kind of question has a few plans the engine knows: the best one, ones that work but are slow, ones that are partly
right, and the common traps (linked to the known mistakes, so a wrong plan is shown failing on OTHER numbers). A plan the
child types is matched to these; with an AI key, GPT judges a plan the engine doesn't recognise. Nothing here ever states
or computes the child's answer: every sentence is checked, and one that would give it away is left out.

Ported from Quest Companion v68.3 (backend/app/approach.py).
"""

from __future__ import annotations

import json
import random
import re
from collections.abc import Callable
from typing import Any

from app.features.engine.concepts import SPECS, show
from app.features.engine.llm import TextModel

BEST, WORKS, PARTLY, WRONG = "best", "works", "partly", "wrong"

# numbers that ARE the answer (or give it away) in the params: never used in the words
ANSWER_KEYS = {
    "sq_root": ["n"],
    "sq_perfect": ["r"],
    "sq_multiplier": ["m", "s"],
    "int_missing": ["m"],
    "int_div": ["q"],
    "co_read": ["x", "y"],
    "co_mid": ["x", "y"],
    "co_reflect": ["x", "y"],
    "co_translate": ["x", "y"],
    "sq_oddsum": ["k"],
    "sq_grow": [],
    "co_quadrant": [],
}


def _A(
    id: str,
    label: str,
    verdict: str,
    why: str,
    rx: str = "",
    mis: str | None = None,
    better: str | None = None,
    tip: str | Callable[[dict[str, Any]], str] | None = None,
    when: Callable[[dict[str, Any]], bool] | None = None,
) -> dict[str, Any]:
    return {
        "id": id,
        "label": label,
        "verdict": verdict,
        "why": why,
        "rx": rx,
        "mis": mis,
        "better": better,
        "tip": tip,
        "when": when,
    }


def _split_tip(v: dict[str, Any]) -> str:
    n = v.get("n", 0)
    m = 13 if n == 12 else 12
    return f"Big squares split nicely: {m} × {m} = {m} × 10 + {m} × {m - 10} = {10 * m} + {m * (m - 10)} = {m * m}."


def _ends(v: dict[str, Any]) -> str:
    u = v["N"] % 10
    c = [str(d) for d in range(10) if d * d % 10 == u]
    return f"A square ending in **{u}** comes from a number ending in **{' or '.join(c)}**: that narrows your guess a lot."


PLANS: dict[str, list[dict[str, Any]]] = {
    "sq_area": [
        _A(
            "edge",
            "Add up the tiles around the edge",
            WRONG,
            "The edge is only the outside ring. The floor is **filled in**, so the tiles in the middle count too.",
            r"edge|around|outside|border|perimeter|(4|four) sides|sides? (4|four) times",
            mis="perimeter",
        ),
        _A(
            "double",
            "Double the side ({n} + {n})",
            WRONG,
            "Doubling gives {n} + {n}, just two rows' worth. A square has **{n} rows** of {n}.",
            r"double|twice|(×|x|\*|times)\s*2\b|plus itself|\+\s*itself",
            mis="doubled",
        ),
        _A(
            "rows",
            "Rows × tiles in each row ({n} × {n})",
            BEST,
            "A square has **{n} rows of {n}**, so one multiplication counts every tile.",
            r"multipl|times|×|\bx\b|\*|squar|\^\s*2|²|rows? (by|of)",
            tip=_split_tip,
        ),
        _A(
            "add_rows",
            "Add {n} + {n} + … ({n} times)",
            WORKS,
            "Adding {n} rows of {n} is exactly what multiplying does, so **{n} × {n}** gets there in one step, with less adding to slip on.",
            r"add|plus|\+|sum",
            better="rows",
        ),
        _A(
            "count",
            "Count every tile one by one",
            WORKS,
            "Counting works, but {n} × {n} tiles one by one is slow and easy to lose track of. **Rows × tiles in each row** counts them all at once.",
            r"count|one by one",
            better="rows",
        ),
    ],
    "sq_units": [
        _A(
            "copy",
            "The last digit stays {u}",
            WRONG,
            "Squaring changes the last digit: {u} × {u} doesn't end in {u}.",
            r"same|stays?|copy|doesn'?t change|unchanged|keep",
            mis="copied_digit",
        ),
        _A(
            "double",
            "Double the last digit",
            WRONG,
            "Doubling is {u} + {u}. Squaring means **{u} × {u}**.",
            r"double|twice|(×|x|\*|times)\s*2\b",
            mis="doubled",
        ),
        _A(
            "last_only",
            "Square only the last digit ({u} × {u})",
            BEST,
            "Only the last digit of {n} decides the last digit of the square. Work out {u} × {u} and keep **its** last digit.",
            r"(only|just).*(last|unit|ones)|last digit.*(squar|×|times|multipl)|(squar|multipl).*last digit|\b{u}\s*(×|x|\*|times)\s*{u}\b",
            tip="This trick works for any size: even a 3-digit number's square ends the way its last digit's square ends.",
        ),
        _A(
            "full",
            "Work out {n} × {n}, then look at the end",
            WORKS,
            "It's correct, but {n} × {n} is a big multiplication, and the tens and hundreds never change the last digit.",
            r"whole|full|entire|work out|calculate|multipl|squar|\b{n}\b",
            better="last_only",
        ),
    ],
    "sq_root": [
        _A(
            "halve",
            "Halve {N}",
            WRONG,
            "A square root isn't half. Halving undoes doubling; the square root undoes **squaring**.",
            r"half|halve|÷\s*2|divided? by (2|two)|/\s*2",
            mis="halved",
        ),
        _A(
            "try",
            "Find the number that times itself makes {N}",
            BEST,
            "That's exactly what a square root is: the side of a square with {N} tiles.",
            r"itself|which number|what number|guess|try|trial|check|square root|√|times|×",
            tip=_ends,
        ),
        _A(
            "factors",
            "Split {N} into equal factor pairs",
            BEST,
            "Pairing equal factors builds the side of the square: take one from each pair.",
            r"factor|prime|pairs?|break|split",
            tip=_ends,
        ),
    ],
    "sq_perfect": [
        _A(
            "even",
            "Pick the even number",
            WRONG,
            "Even or odd doesn't decide it: 36 is a square and 38 isn't; 49 is a square and 47 isn't.",
            r"\beven\b|\bodd\b",
        ),
        _A(
            "big",
            "Pick the biggest (or smallest) one",
            WRONG,
            "Size doesn't decide it either. A perfect square is **some whole number × itself**.",
            r"biggest|largest|smallest|highest|lowest|greatest",
        ),
        _A(
            "check",
            "Check each: is it a number × itself?",
            BEST,
            "That's the definition of a perfect square, so it always works.",
            r"check|test|try|each|every|itself|times|×|multipl|square root|√",
            tip="Speed trick: squares never end in **2, 3, 7 or 8**, so you can cross those out at once.",
        ),
        _A(
            "digits",
            "Cross out ones ending in 2, 3, 7 or 8 first",
            BEST,
            "Squares never end in 2, 3, 7 or 8, so those can't be squares. Then check what's left.",
            r"last digit|ends? in|ending|units",
        ),
    ],
    "sq_count": [
        _A(
            "root_b",
            "Just take the square root of {b}",
            WRONG,
            "√{b} counts the squares from 1, not from {a}: the ones below {a} must not be counted.",
            r"(just|only).*(root|√)|(root|√)\s*(of\s*)?{b}\b",
            mis="just_root",
            when=lambda p: p["a"] > 1,
        ),
        _A(
            "ends",
            "Find the first and last side that fit, then count",
            BEST,
            "Find the smallest number whose square is at least {a} and the largest whose square is at most {b}, then count from one to the other, **both ends included**.",
            r"(first|smallest).*(last|biggest|largest)|roots?|√",
        ),
        _A(
            "list",
            "List the squares from {a} to {b}",
            BEST,
            "Listing works and you can see every one.",
            r"list|write (them|all|down)|one by one|count (them|each)",
            tip="For a long range, the first-and-last trick is quicker: count the sides, not the squares.",
        ),
        _A(
            "subtract",
            "Last side − first side",
            PARTLY,
            "Close! Subtracting misses one: when you count from one number to another, **both ends** count, so add 1.",
            r"subtract|minus|difference|take away",
            mis="missed_one",
        ),
    ],
    "sq_oddsum": [
        _A(
            "square_last",
            "Square the last number ({last})",
            WRONG,
            "{last} is the last odd number, not **how many** odd numbers there are.",
            r"(squar|×|times).*(last|\b{last}\b)|\b{last}\s*(×|x|\*)\s*{last}\b",
            mis="used_last",
        ),
        _A(
            "double",
            "Double how many there are",
            WRONG,
            "Adding the odd numbers makes a **square**, not a double: 1 + 3 = 2 × 2, 1 + 3 + 5 = 3 × 3.",
            r"double|twice|(×|x|\*|times)\s*2\b",
            mis="doubled",
        ),
        _A(
            "count",
            "Count the odd numbers, then square that count",
            BEST,
            "Adding the first few odd numbers always makes a square: 1 + 3 = 2 × 2, 1 + 3 + 5 = 3 × 3, so count them and square the count.",
            r"(how many|count).*(squar|itself|×)|squar.*(count|how many|number of)",
        ),
        _A(
            "add",
            "Add them one by one",
            WORKS,
            "Adding works, but it's long and easy to slip. **Count them, then square the count**: one step.",
            r"add|sum|plus|total|\+",
            better="count",
        ),
    ],
    "sq_multiplier": [
        _A(
            "self",
            "Multiply {N} by itself",
            WRONG,
            "{N} × {N} is a square, but we want the **smallest** number to multiply by.",
            r"itself|by {N}\b|\b{N}\s*(×|x|\*)\s*{N}\b|square it",
            mis="the_number",
        ),
        _A(
            "pairs",
            "Prime factors: pair them, multiply by the lonely ones",
            BEST,
            "In a perfect square every prime factor comes in pairs, so the lonely factors are exactly what's missing.",
            r"prime|factor|pair",
        ),
        _A(
            "try",
            "Try ×2, ×3, ×4… until it's a square",
            WORKS,
            "Trying works, but it can take many tries. **Pairing the prime factors** finds it straight away.",
            r"try|guess|one by one|check each|until",
            better="pairs",
        ),
    ],
    "sq_grow": [
        _A(
            "no_corner",
            "Add {n} + {n}",
            WRONG,
            "A new row and a new column, yes, but that misses the **corner tile** where they meet.",
            r"\b{n}\s*\+\s*{n}\b(?!\s*\+)|double|twice",
            mis="no_corner",
        ),
        _A(
            "total",
            "Work out {n1} × {n1}",
            WRONG,
            "That's every tile in the new square. The question asks only for the **new** tiles.",
            r"\b{n1}\s*(×|x|\*|times)\s*{n1}\b|square {n1}|new square",
            mis="total",
        ),
        _A(
            "strips",
            "A new row, a new column, plus the corner",
            BEST,
            "Growing by one adds a strip along one side, a strip along the other, and one corner tile.",
            r"corner|(row|column|side).*(\+\s*1|plus (1|one)|one more)",
            tip="Another way that always works: big square − small square.",
        ),
        _A(
            "subtract",
            "Big square − small square",
            BEST,
            "All the tiles now minus all the tiles before = the new ones.",
            r"subtract|minus|difference|take away|−|-",
            tip="Quicker still: a row of {n}, a column of {n}, and 1 corner.",
        ),
    ],
    "int_add": [
        _A(
            "sizes",
            "Add {abs_a} and {b} (ignore the minus)",
            WRONG,
            "The minus matters: {a} is **below zero**, so the first {abs_a} steps only bring you back to 0.",
            r"(ignore|without|forget).*(sign|minus|negative)|just add|add (them|both|the numbers)",
            mis="added_sizes",
        ),
        _A(
            "minus",
            "The answer is negative because of the minus",
            WRONG,
            "You start below zero, but {b} steps up is more than enough to cross 0, so you end **above** zero.",
            r"(answer|it|result).*(negative|minus)|negative answer",
            mis="sign_flip",
            when=lambda p: p["b"] > abs(p["a"]),
        ),
        _A(
            "line",
            "Start at {a}, move {b} steps up the number line",
            BEST,
            "A number line shows it exactly: start below zero and climb.",
            r"number line|steps?|move|jump|count up|go up|climb",
            tip="Jump to 0 first ({abs_a} steps), then the rest is easy.",
        ),
        _A(
            "zero",
            "Climb to 0 first, then add what's left",
            BEST,
            "Splitting at zero is the cleanest way to cross it.",
            r"(to|reach|get to) (0|zero)( first)?|split",
        ),
    ],
    "int_sub": [
        _A(
            "swap",
            "Do {b} − {a} (bigger minus smaller)",
            WRONG,
            "Swapping changes the question. You take {b} **away from** {a}, and {b} is more than you have, so you go below zero.",
            r"(bigger|larger).*(smaller|minus)|swap|\b{b}\s*(−|-|minus)\s*{a}\b|other way",
            mis="no_sign",
        ),
        _A(
            "add",
            "Add the two numbers",
            WRONG,
            "Taking away moves **down** the number line, never up.",
            r"\badd|plus|\+|sum",
            mis="added",
        ),
        _A(
            "line",
            "Start at {a}, move {b} steps down",
            BEST,
            "Down the number line is exactly what taking away means.",
            r"number line|steps?|move|jump|count down|go down",
            tip="Down to 0 takes {a} steps; the rest goes below zero.",
        ),
    ],
    "int_diff": [
        _A(
            "sizes",
            "Do {b} − {abs_a} (ignore the minus)",
            WRONG,
            "Across zero the gap is bigger: you need the steps on **both sides** of 0.",
            r"\b{b}\s*(−|-|minus)\s*{abs_a}\b|(ignore|without|forget).*(sign|minus)",
            mis="subtracted_sizes",
        ),
        _A(
            "gap",
            "Steps below zero + steps above zero",
            BEST,
            "From {a} up to 0 is one part; from 0 up to {b} is the other. Add the two parts.",
            r"(below|under).*(above|over)|both sides|(to|from) (0|zero)",
        ),
        _A(
            "line",
            "Count the steps along a number line",
            BEST,
            "Counting along the line always gives the gap.",
            r"number line|count|steps|jump",
            tip="Faster: steps below zero + steps above zero.",
        ),
        _A(
            "subtract",
            "Subtract: {b} − ({a})",
            PARTLY,
            "That works **only if you keep the minus**: {b} − ({a}) = {b} + {abs_a}.",
            r"subtract|minus|take away|difference",
        ),
    ],
    "int_mul": [
        _A(
            "flip",
            "Negative × positive is positive",
            WRONG,
            "The same drop again and again keeps going **down**, so negative × positive is negative.",
            r"(positive|plus) (answer|result)|(answer|result|it).*positive",
            mis="sign_flip",
        ),
        _A(
            "add",
            "Add {a} and {b}",
            WRONG,
            "Multiplying means {b} **groups** of {a}, not {a} plus {b}.",
            r"\badd|plus|sum",
            mis="added",
        ),
        _A(
            "repeat",
            "{a}, again and again, {b} times",
            BEST,
            "{b} drops of {abs_a}: that's what ({a}) × {b} means.",
            r"repeat|again|groups?|added .* times",
        ),
        _A(
            "sign",
            "Multiply the sizes, then use the sign rule",
            BEST,
            "Sizes first ({abs_a} × {b}), then negative × positive = negative.",
            r"sign|rule|sizes|then (add|put) (the|a) (minus|negative)|multipl",
        ),
    ],
    "int_div": [
        _A(
            "flip",
            "Negative ÷ positive is positive",
            WRONG,
            "Sharing a debt keeps it a debt: negative ÷ positive is **negative**.",
            r"(positive|plus) (answer|result)|(answer|result|it).*positive",
            mis="sign_flip",
        ),
        _A(
            "sub",
            "Do {N} − {b}",
            WRONG,
            "Dividing is **sharing into equal groups**, not taking away once.",
            r"subtract|minus|take away",
            mis="subtracted",
        ),
        _A(
            "sign",
            "Divide the sizes, then use the sign rule",
            BEST,
            "Sizes first, then negative ÷ positive = negative.",
            r"sign|rule|sizes|divide",
        ),
        _A(
            "check",
            "Ask: what × {b} makes {N}?",
            BEST,
            "Division undoes multiplication, so this check always works.",
            r"(what|which).*(×|times|multipl)|check|reverse|undo",
        ),
    ],
    "int_missing": [
        _A(
            "wrong_way",
            "Add {c} and {a}",
            WRONG,
            "Adding moves the wrong way. The missing number is the **gap** from {a} to {c}.",
            r"\badd|plus|\+|sum",
            mis="wrong_way",
        ),
        _A(
            "line",
            "Count the steps from {a} to {c}",
            BEST,
            "The missing number is how far you move from {a} to reach {c}.",
            r"count|steps|number line|from .* to|gap|distance",
        ),
        _A(
            "undo",
            "Undo it: {c} − ({a})",
            BEST,
            "Subtracting undoes adding. Keep the minus sign in the brackets!",
            r"subtract|minus|take away|undo|reverse|−|-",
        ),
    ],
    "int_order": [
        _A(
            "close",
            "The negative closest to 0",
            WRONG,
            "Closest to zero is the **biggest** negative. The smallest is the one furthest **left**.",
            r"(close|nearest|near).*(0|zero)",
            mis="closest_to_zero",
        ),
        _A(
            "big",
            "The one that looks biggest",
            WRONG,
            "Below zero, a bigger size means **further left**, so it's smaller.",
            r"biggest|largest|most|highest",
            mis="biggest",
        ),
        _A(
            "line",
            "Put them on a number line; leftmost is smallest",
            BEST,
            "The number line settles it every time.",
            r"number line|left|furthest|order|arrange|sort",
        ),
        _A(
            "neg",
            "Among the negatives, the biggest size is smallest",
            BEST,
            "Right: −9 is further below zero than −2.",
            r"(negative|minus).*(big|large|far)",
        ),
    ],
    "int_pattern": [
        _A(
            "reverse",
            "Go the other way from the last number",
            WRONG,
            "The pattern keeps going the **same** way: same step, same direction.",
            r"reverse|other way|opposite|back",
            mis="wrong_way",
        ),
        _A(
            "step",
            "Find the step, then do it once more",
            BEST,
            "Every term changes by the same step, so do it one more time.",
            r"step|difference|gap|each time|pattern|goes (up|down) by|add|subtract",
        ),
        _A(
            "line",
            "Hop along a number line by the same step",
            BEST,
            "Hops of the same size on a line show it clearly, even across zero.",
            r"number line|hop|jump",
        ),
    ],
    "co_read": [
        _A(
            "swap",
            "Up or down first, then across",
            WRONG,
            "In (x, y), **across comes first**. Swapping them names a different point.",
            r"(up|down|y).*(first|then (across|x|right|left))|y first",
            mis="swapped",
        ),
        _A(
            "nosign",
            "Just count squares; signs don't matter",
            WRONG,
            "Signs tell the direction: left of the centre is negative, below it is negative.",
            r"(ignore|forget|no|without).*(sign|minus|negative)|signs? (don'?t|do not) matter",
            mis="sign_x",
        ),
        _A(
            "across",
            "Across first (x), then up or down (y)",
            BEST,
            "That's how (x, y) is read, every time.",
            r"(across|x first|horizontal|right|left).*(up|down|\by\b|vertical)|x then y",
        ),
        _A(
            "count",
            "Count squares from the centre (0, 0)",
            BEST,
            "Counting from the centre gives both the size and the direction.",
            r"count|centre|center|origin|0\s*,\s*0",
            tip="Remember the signs: left and down are negative.",
        ),
    ],
    "co_plot": [
        _A(
            "swap",
            "Move up or down by the first number",
            WRONG,
            "The first number is **x**: it moves you across, not up.",
            r"(up|down).*first|first.*(up|down)|y first",
            mis="swapped",
        ),
        _A(
            "nosign",
            "Move right for every number",
            WRONG,
            "A negative x means **left**, and a negative y means **down**.",
            r"(always|just) (right|up)|ignore.*sign",
            mis="sign_x",
        ),
        _A(
            "across",
            "Across by x, then up or down by y",
            BEST,
            "Exactly how (x, y) is plotted.",
            r"(across|right|left|x).*(up|down|\by\b)|x then y",
        ),
    ],
    "co_mid": [
        _A(
            "nohalf",
            "Add the x's, add the y's",
            WRONG,
            "Adding is only half the job: the midpoint is the **average**, so halve each total.",
            r"^(?!.*(half|halve|÷|divide|average|mean)).*(add|sum|plus)",
            mis="not_halved",
        ),
        _A(
            "diff",
            "Subtract: x2 − x1 and y2 − y1",
            WRONG,
            "That's how far apart they are, not the point in the middle. The middle is the **average**.",
            r"subtract|difference|minus|take away",
            mis="difference",
        ),
        _A(
            "avg",
            "Average the x's, average the y's",
            BEST,
            "Halfway is the average of the two ends, in each direction.",
            r"average|mean|half|halve|÷\s*2|divide by (2|two)",
        ),
        _A(
            "count",
            "Count halfway across and halfway up on the grid",
            BEST,
            "On the grid you can see the middle.",
            r"count|halfway|middle|grid",
            tip="With bigger numbers, averaging is quicker than counting.",
        ),
    ],
    "co_quadrant": [
        _A(
            "swap",
            "Read y first",
            WRONG,
            "In (x, y), the first number is x: across. Reading y first can land you in the wrong quarter.",
            r"y first|(up|down).*first",
            mis="swapped",
        ),
        _A(
            "signs",
            "Look at the signs of x and y",
            BEST,
            "Each quadrant has its own pair of signs: (+, +) is I, (−, +) is II, (−, −) is III, (+, −) is IV.",
            r"sign|positive|negative|plus|minus",
        ),
        _A(
            "plot",
            "Plot it and see which corner it's in",
            BEST,
            "Plotting always works.",
            r"plot|draw|graph|picture|see|grid",
            tip="Faster: just look at the two signs.",
        ),
    ],
    "co_dist": [
        _A(
            "sizes",
            "Subtract the sizes, ignoring signs",
            WRONG,
            "When the points are on opposite sides of an axis, the distance is the steps on **both** sides added.",
            r"(ignore|without|forget).*(sign|minus)",
            mis="subtracted_sizes",
        ),
        _A(
            "count",
            "Count the steps along the line between them",
            BEST,
            "Counting along the grid line always gives the distance.",
            r"count|steps|number line|grid",
        ),
        _A(
            "parts",
            "Steps to the axis + steps beyond it",
            BEST,
            "Split the trip at the axis and add the two parts.",
            r"axis|zero|\b0\b|both sides|add",
        ),
        _A(
            "subtract",
            "Subtract the two changing coordinates",
            PARTLY,
            "That works **if you keep the signs** (and take the size of the result).",
            r"subtract|minus|difference",
        ),
    ],
    "co_reflect": [
        _A(
            "both",
            "Flip both signs",
            WRONG,
            "A mirror flips only **one** direction. The coordinate along the mirror line stays the same.",
            r"both|all|every",
            mis="both",
        ),
        _A(
            "same",
            "It stays the same point",
            WRONG,
            "A mirror image is on the **other side** of the line.",
            r"same point|nothing changes|stays|unchanged",
            mis="unchanged",
        ),
        _A(
            "flip",
            "Keep {keeps}, flip the sign of {flips}",
            BEST,
            "Across the {keeps}-axis the {keeps} stays put and the {flips} changes sign.",
            r"(keep|same|stays?).*(flip|change|opposite|negative)|(flip|change).*sign",
        ),
        _A(
            "mirror",
            "Same distance on the other side of the mirror line",
            BEST,
            "That's exactly what a mirror does.",
            r"mirror|distance|other side|fold",
        ),
    ],
    "co_translate": [
        _A(
            "swap",
            "Right/left changes y; up/down changes x",
            WRONG,
            "Across (right/left) changes **x**; up/down changes **y**.",
            r"(left|right).*(change|is).*\by\b|(up|down).*(change|is).*\bx\b",
            mis="swapped",
        ),
        _A(
            "signs",
            "Always add the moves",
            WRONG,
            "Left and down **subtract**; right and up add.",
            r"always add|just add|ignore.*direction",
            mis="sign_x",
        ),
        _A(
            "moves",
            "{xdir} {dx} changes x; {ydir} {dy} changes y",
            BEST,
            "One move for each coordinate: across changes x, up/down changes y.",
            r"(x|across|right|left).*(y|up|down)|move|add|subtract",
        ),
    ],
}


def has(cid: str) -> bool:
    return cid in PLANS


def _vars(cid: str, p: dict[str, Any]) -> dict[str, Any]:
    v = {
        k: x
        for k, x in p.items()
        if k not in ANSWER_KEYS.get(cid, []) and not isinstance(x, (list, dict))
    }
    try:
        v.update({k: x for k, x in SPECS[cid].facts(p).items() if k not in ("answer",)})
    except Exception:  # noqa: BLE001
        pass
    for k in ("a", "b", "c", "N"):
        if isinstance(p.get(k), int):
            v[f"abs_{k}"] = abs(p[k])
    if isinstance(p.get("n"), int):
        v["u"] = p["n"] % 10
    return v


def _fill(text: str, v: dict[str, Any]) -> str | None:
    try:
        out = text.format(**v)
    except (KeyError, IndexError, ValueError):
        return None
    return re.sub(r"(?<![\w)])-(?=\d)", "−", out)  # a real minus sign: −7


def _num_re(x: Any) -> str:
    s = str(x)
    return rf"(?<![\d.]){re.escape(s)}(?!\d|\.\d)|(?<![\d.]){re.escape(s.replace('-', '−'))}(?!\d|\.\d)"


def _given(prob: dict[str, Any]) -> str:
    return re.sub(r"\*+", "", f"{prob.get('story', '')} {prob.get('question', '')}").replace(
        "−", "-"
    )


def _leaks(cid: str, p: dict[str, Any], prob: dict[str, Any]) -> list[str]:
    """Regexes for the answer's numbers that are NOT already in the question."""
    ans = SPECS[cid].answer(p)
    parts = ans if isinstance(ans, tuple) else (ans,)
    g = _given(prob)
    out = [_num_re(x) for x in parts if not re.search(_num_re(x), g)]
    if isinstance(ans, tuple):
        out.append(re.escape(show(ans)))
    return out


def safe(text: str, cid: str, p: dict[str, Any], prob: dict[str, Any]) -> str:
    """Drop any sentence that would give the child's answer away."""
    rx = _leaks(cid, p, prob)
    keep = [
        s
        for s in re.split(r"(?<=[.!?])\s+", text)
        if not any(re.search(r, re.sub(r"\*+", "", s).replace("−", "-")) for r in rx)
    ]
    return " ".join(keep).strip()


def options(
    cid: str,
    p: dict[str, Any],
    prob: dict[str, Any],
    rng: random.Random,
    exclude: str | None = None,
) -> list[dict[str, str]]:
    """The plans offered as chips: at most 4, always including a best plan, shuffled so it isn't always first.
    Their labels never contain the answer."""
    v = _vars(cid, p)
    good: list[dict[str, str]] = []
    other: list[dict[str, str]] = []
    for a in PLANS.get(cid, []):
        if a["id"] == exclude or (a["when"] and not a["when"](p)):
            continue
        lab = _fill(a["label"], v)
        if lab and safe(lab, cid, p, prob) == lab:
            (good if a["verdict"] == BEST else other).append({"id": a["id"], "label": lab})
    rng.shuffle(good)
    rng.shuffle(other)
    out = good[:1] + other[:2] + good[1:2]
    out += [x for x in good[2:] + other[2:] if x not in out][: max(0, 4 - len(out))]
    rng.shuffle(out)
    return out[:4]


def match(cid: str, p: dict[str, Any], text: str) -> dict[str, Any] | None:
    """The engine's reading of a typed plan: wrong plans are checked first (they're specific), then the best, then the rest."""
    v = {k: re.escape(str(x)) for k, x in _vars(cid, p).items()}
    t = text.lower().replace("−", "-")
    order = sorted(
        PLANS.get(cid, []), key=lambda a: {WRONG: 0, BEST: 1, PARTLY: 2, WORKS: 3}[a["verdict"]]
    )
    for a in order:
        if a["when"] and not a["when"](p):
            continue
        rx = _fill(a["rx"], v) if a["rx"] else None
        if rx and re.search(rx, t, re.I):
            return a
    return None


def by_id(cid: str, pid: str) -> dict[str, Any] | None:
    return next((a for a in PLANS.get(cid, []) if a["id"] == pid), None)


DESC: dict[str, Callable[[dict[str, Any]], str]] = {
    "sq_area": lambda p: f"a {p['n']} by {p['n']} square",
    "sq_units": lambda p: f"the last digit of {p['n']}²",
    "sq_root": lambda p: f"√{p['N']}",
    "sq_grow": lambda p: f"a {p['n']} by {p['n']} square growing to {p['n1']} by {p['n1']}",
    "sq_oddsum": lambda p: f"1 + 3 + … + {p['last']}",
    "sq_count": lambda p: f"squares from {p['a']} to {p['b']}",
    "sq_multiplier": lambda p: f"making {p['N']} a perfect square",
    "int_add": lambda p: f"{p['a']} + {p['b']}",
    "int_sub": lambda p: f"{p['a']} − {p['b']}",
    "int_diff": lambda p: f"the gap from {p['a']} to {p['b']}",
    "int_mul": lambda p: f"({p['a']}) × {p['b']}",
    "int_div": lambda p: f"({p['N']}) ÷ {p['b']}",
    "int_missing": lambda p: f"{p['a']} + ? = {p['c']}",
    "co_mid": lambda p: f"the midpoint of ({p['x1']}, {p['y1']}) and ({p['x2']}, {p['y2']})",
    "co_reflect": lambda p: f"reflecting ({p['px']}, {p['py']}) in the {p['axis']}-axis",
}


def demo(cid: str, mis: str, own: dict[str, Any], rng: random.Random) -> str | None:
    """The wrong plan, tried on OTHER numbers: what it gives vs. the real answer (never the child's numbers or answer)."""
    spec, own_ans = SPECS[cid], SPECS[cid].answer(own)
    if cid not in DESC:
        return None
    for _ in range(60):
        q = spec.pick(1, rng)
        if q == own:
            continue
        ans, wrong = spec.answer(q), spec.wrong(q).get(mis)
        if wrong is None or wrong == -999 or wrong == ans or ans == own_ans or wrong == own_ans:
            continue
        return re.sub(
            r"(?<![\w)])-(?=\d)",
            "−",
            f"Try that plan on {DESC[cid](q)}: it gives **{show(wrong)}**, but the real answer is **{show(ans)}**.",
        )
    return None


HEAD = {
    BEST: "✅ **Great plan!**",
    WORKS: "👍 **That will work.**",
    PARTLY: "🟡 **Partly right.**",
    WRONG: "🤔 **Careful: that plan breaks.**",
}


def respond(
    cid: str, p: dict[str, Any], prob: dict[str, Any], a: dict[str, Any], rng: random.Random
) -> dict[str, Any]:
    """The guide's answer to a plan: verdict, where it breaks (with a check on other numbers), or a faster/cleverer way."""
    v = _vars(cid, p)
    lines = [HEAD[a["verdict"]], _fill(a["why"], v) or ""]
    better = by_id(cid, a["better"]) if a.get("better") else None
    if better:
        lab = _fill(better["label"], v)
        if (
            lab and lab.split(" (")[0].lower() not in lines[1].lower()
        ):  # not when the reason already names it
            lines.append(f"Faster: **{lab}**.")
    if a["verdict"] == BEST and a.get("tip"):
        tip = a["tip"](v) if callable(a["tip"]) else _fill(a["tip"], v)
        if tip:
            lines.append(f"💡 Another clever way: {tip}")
    if a["verdict"] in (WRONG, PARTLY) and a.get("mis"):
        d = demo(cid, a["mis"], p, rng)
        if d:
            lines.append(d)
    lines = [s for s in (safe(x, cid, p, prob) for x in lines if x) if s]
    go = {
        BEST: "Go for it! ▶",
        WORKS: "Go for it! ▶",
        PARTLY: "Try it with that fix ▶",
        WRONG: "Pick another plan",
    }[a["verdict"]]
    return {
        "verdict": a["verdict"],
        "plan": a["id"],
        "lines": lines,
        "say": " ".join(lines),
        "go": go,
        "mis": a.get("mis"),
    }


JUDGE = """A child in Class {grade} (India) is about to solve this maths question:
{question}
Before answering, they described their plan: "{plan}"
Plans we know for this kind of question: {known}
Reply with JSON only: {{"match": id of the known plan it is (or null), "verdict": "best"|"works"|"partly"|"wrong"|"unclear",
"reply": "2-3 short, warm sentences to the child: if the plan works say so and, if there is one, a faster or more creative way and why;
if it is wrong or partly wrong, say exactly where the reasoning breaks and point to the right path", "better": id of a known better plan or null}}
NEVER give, compute or hint the final answer to their question."""


def judge(
    model: TextModel | None,
    grade: int,
    rng: random.Random,
    cid: str,
    p: dict[str, Any],
    prob: dict[str, Any],
    text: str,
) -> dict[str, Any] | None:
    """GPT reads a plan the engine didn't recognise. Its words are checked like everything else (no answer)."""
    if model is None:
        return None
    v = _vars(cid, p)
    known = [
        {"id": a["id"], "plan": _fill(a["label"], v), "verdict": a["verdict"]}
        for a in PLANS.get(cid, [])
    ]
    sys_ = JUDGE.format(
        grade=grade,
        question=f"{prob.get('story', '')} {prob.get('question', '')}"[:600],
        plan=text[:300].replace('"', "'"),
        known=json.dumps(known, ensure_ascii=False),
    )
    try:
        raw = model.complete(sys_, text[:300], max_tokens=300, json=True)
        found = re.search(r"\{.*\}", raw, re.S)
        if found is None:
            return None
        r = json.loads(found.group(0))
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(r, dict):
        return None
    a = by_id(cid, str(r.get("match") or ""))
    if a:
        out = respond(cid, p, prob, a, rng)
        out["source"] = "GPT matched it to a known plan"
        return out
    verdict = r.get("verdict") if r.get("verdict") in (BEST, WORKS, PARTLY, WRONG) else None
    reply = safe(re.sub(r"\s+", " ", str(r.get("reply") or ""))[:500], cid, p, prob)
    if not verdict or len(reply) < 12:
        return None
    lines = [HEAD[verdict], reply]
    b = by_id(cid, str(r.get("better") or ""))
    if b and verdict != WRONG:
        lab = _fill(b["label"], v)
        if lab:
            lines.append(safe(f"Faster: **{lab}**.", cid, p, prob))
    go = {
        BEST: "Go for it! ▶",
        WORKS: "Go for it! ▶",
        PARTLY: "Try it with that fix ▶",
        WRONG: "Pick another plan",
    }[verdict]
    return {
        "verdict": verdict,
        "plan": "gpt",
        "lines": [x for x in lines if x],
        "say": " ".join(x for x in lines if x),
        "go": go,
        "mis": None,
        "source": "GPT judged the plan (checked: no answer)",
    }
