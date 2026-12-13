"""Pictures that go with a tutor explanation.

The tutor never draws anything. It (or a plain rule) picks one of a few pictures from this
library and the numbers to put in it. Each picture comes with the sentences that walk through
it, written here from the numbers, so the picture and the words always agree. A picture for a
question the learner has not solved yet never shows the answer: it uses a different example.
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal
from math import isqrt
from typing import Any

SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def sup(k: int) -> str:
    return str(k).translate(SUP)


def times(base: int, count: int) -> str:
    return " × ".join([str(base)] * count)


@dataclass(frozen=True)
class Visual:
    kind: str
    params: dict[str, int]
    title: str
    steps: list[str]
    swapped: bool = False  # a different example was used, so the answer is not given away
    extra: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "params": self.params,
            "title": self.title,
            "steps": self.steps,
            "swapped": self.swapped,
        }


# Pictures for one specific idea. If the question names the idea, the rules choose the picture.
NAMED_BY_THE_QUESTION = frozenset({"add_squares", "subtract_squares", "peel_layers"})
KINDS = (
    "square_vs_double", "square_growth", "odd_layers", "root_tiles", "number_line",
    "cube_layers", "factor_tree", "prime_pairs", "powers_multiply", "powers_divide", "powers_nested",
    "power_ladder", "square_numbers", "power_meaning", "peel_layers",
    "add_squares", "subtract_squares",
)  # fmt: skip
# Example numbers to fall back on, in the order to try them, when the first choice would give
# the answer away.
ALTERNATIVES: dict[str, list[dict[str, int]]] = {
    "square_vs_double": [{"n": n} for n in (5, 6, 4, 7, 8, 9, 3)],
    "square_growth": [{"n": n} for n in (4, 5, 6, 3, 7, 8, 9)],
    "odd_layers": [{"n": n} for n in (5, 6, 4, 7, 3)],
    "root_tiles": [{"n": n} for n in (5, 6, 4, 7, 3, 8)],
    "number_line": [{"n": n} for n in (50, 30, 20, 70, 90)],
    "cube_layers": [{"n": n} for n in (3, 4, 2, 5)],
    "factor_tree": [{"n": n} for n in (36, 60, 48, 90, 84)],
    "prime_pairs": [{"n": n} for n in (36, 100, 144, 196, 225)],
    "powers_multiply": [{"base": b, "m": m, "k": k} for b, m, k in ((2, 3, 2), (3, 2, 3), (5, 2, 2), (2, 4, 1), (10, 2, 3))],
    "powers_divide": [{"base": b, "m": m, "k": k} for b, m, k in ((2, 5, 2), (3, 4, 2), (5, 4, 1), (2, 4, 3), (10, 5, 2))],
    "powers_nested": [{"base": b, "m": m, "k": k} for b, m, k in ((2, 3, 2), (3, 2, 2), (5, 2, 3), (2, 2, 3))],
    "power_ladder": [{"base": b} for b in (2, 3, 5, 10)],
    "square_numbers": [{"n": n} for n in (5, 6, 4, 7, 3)],
    "peel_layers": [{"n": n} for n in (5, 6, 4, 7, 3, 8)],
    "add_squares": [{"a": a, "b": b} for a, b in ((2, 3), (1, 2), (2, 4), (3, 3), (2, 5), (3, 4), (3, 6))],
    "subtract_squares": [{"a": a, "b": b} for a, b in ((5, 3), (4, 3), (6, 2), (7, 4), (5, 2), (8, 3))],
    "power_meaning": [{"base": b, "m": m} for b, m in ((2, 4), (3, 3), (5, 2), (2, 5), (10, 3))],
}  # fmt: skip
RANGES: dict[str, dict[str, tuple[int, int]]] = {
    "square_vs_double": {"n": (3, 15)}, "square_growth": {"n": (1, 14)}, "odd_layers": {"n": (2, 10)},
    "root_tiles": {"n": (2, 15)}, "number_line": {"n": (2, 400)}, "cube_layers": {"n": (2, 6)},
    "factor_tree": {"n": (4, 1000)}, "prime_pairs": {"n": (4, 2000)}, "powers_multiply": {"base": (2, 10), "m": (1, 5), "k": (1, 5)},
    "powers_divide": {"base": (2, 10), "m": (1, 6), "k": (0, 6)},
    "powers_nested": {"base": (2, 10), "m": (1, 5), "k": (1, 4)}, "power_ladder": {"base": (2, 10)},
    "square_numbers": {"n": (2, 8)}, "peel_layers": {"n": (2, 15)},
    "add_squares": {"a": (1, 8), "b": (1, 8)}, "subtract_squares": {"a": (2, 10), "b": (1, 9)}, "power_meaning": {"base": (2, 10), "m": (1, 6)},
}  # fmt: skip


def prime_factors(n: int) -> list[int]:
    out, p = [], 2
    while n > 1 and p * p <= n:
        while n % p == 0:
            out.append(p)
            n //= p
        p += 1
    return out + ([n] if n > 1 else [])


def build(kind: str, params: dict[str, int]) -> Visual | None:
    """Make a picture from its numbers, or None if the numbers are not allowed."""
    ranges = RANGES.get(kind)
    if ranges is None or set(params) != set(ranges):
        return None
    if any(not lo <= params[key] <= hi for key, (lo, hi) in ranges.items()):
        return None
    n = params.get("n", 0)
    base, m, k = params.get("base", 0), params.get("m", 0), params.get("k", 0)
    if kind == "square_vs_double":
        return Visual(kind, params, f"{n}² and {n} × 2 are different", [
            f"{n}² is {n} rows with {n} tiles in each row. That is {n} × {n} = {n * n} tiles.",
            f"{n} × 2 is only 2 rows of {n} tiles. That is {n * 2} tiles.",
            f"So {n}² is {n * n} tiles, but {n} × 2 is only {n * 2}. The small 2 does not mean 'times 2'.",
        ])  # fmt: skip
    if kind == "square_growth":
        return Visual(kind, params, f"How a {n} × {n} square grows", [
            f"Start with a {n} × {n} square. It has {n * n} tiles.",
            f"Add a new row of {n} tiles along one side.",
            f"Add a new column of {n} tiles along the next side.",
            "The new row and column leave one corner empty. Add 1 corner tile.",
            f"{n} + {n} + 1 = {2 * n + 1} new tiles. {n * n} + {2 * n + 1} = {(n + 1) ** 2}, which is {n + 1} × {n + 1}.",
        ])  # fmt: skip
    if kind == "odd_layers":
        odds = " + ".join(str(2 * i + 1) for i in range(n))
        layers = [
            f"Layer {i + 1} adds {2 * i + 1} tile{'s' if i else ''}"
            + (". Start here." if i == 0 else f", the next odd number. Now there are {(i + 1) ** 2} tiles, a {i + 1} × {i + 1} square.")
            for i in range(n)
        ]  # fmt: skip
        return Visual(kind, params, "Odd numbers make squares", [
            *layers,
            f"All the layers together: {odds} = {n * n}, which is {n}².",
        ])  # fmt: skip
    if kind == "root_tiles":
        return Visual(kind, params, f"√{n * n} = {n}", [
            f"Take {n * n} tiles.",
            f"Arrange them in a square: {n} rows with {n} tiles in each row.",
            f"One side has {n} tiles, so the square root of {n * n} is {n}. Check: {n} × {n} = {n * n}.",
        ])  # fmt: skip
    if kind == "number_line":
        low = isqrt(n)
        return Visual(kind, params, f"Where √{n} sits", [
            f"{low}² = {low * low} and {low + 1}² = {(low + 1) ** 2}. {n} is between them.",
            f"So √{n} is between {low} and {low + 1}.",
        ])  # fmt: skip
    if kind == "cube_layers":
        return Visual(kind, params, f"A cube with {n} small cubes along each edge", [
            f"A cube with {n} small cubes along each edge.",
            f"One flat layer is {n} × {n} = {n * n} small cubes.",
            f"There are {n} layers, so {n * n} × {n} = {n ** 3} small cubes. That is {n}³.",
        ])  # fmt: skip
    if kind == "factor_tree":
        primes = prime_factors(n)
        if len(primes) == 1:
            return Visual(kind, params, f"A factor tree for {n}", [
                f"{n} is already a prime number. It cannot be split, so its tree is just {n}.",
            ])  # fmt: skip
        steps, current = [], n
        for p in primes[:-1]:
            rest = current // p
            tail = (
                f"{rest} is prime too."
                if len(prime_factors(rest)) == 1
                else f"{rest} is not prime yet, so split it again."
            )
            steps.append(
                f"Split {current} into {p} × {rest}. {p} is prime, so that branch stops. {tail}"
            )
            current = rest
        steps.append(f"Every branch now ends in a prime: {n} = {' × '.join(map(str, primes))}.")
        return Visual(kind, params, f"A factor tree for {n}", steps)
    if kind == "prime_pairs":
        primes = prime_factors(n)
        pairs = [p for p in sorted(set(primes)) for _ in range(primes.count(p) // 2)]
        alone = [p for p in sorted(set(primes)) if primes.count(p) % 2]
        product = " × ".join(str(p) for p in primes)
        last = (
            f"Every prime has a partner, so {n} is a square number. One from each pair: {' × '.join(map(str, pairs))} = {isqrt(n)}."
            if not alone else
            f"{', '.join(map(str, alone))} {'has' if len(alone) == 1 else 'have'} no partner, so {n} is not a square number."
        )  # fmt: skip
        pair_text = ", ".join(f"({p}, {p})" for p in pairs) or "no pairs"
        return Visual(kind, params, f"Pairing the prime factors of {n}", [
            f"{n} = {product}.",
            f"Put equal prime factors in pairs: {pair_text}.",
            last,
        ])  # fmt: skip
    if kind == "powers_multiply":
        return Visual(kind, params, f"{base}{sup(m)} × {base}{sup(k)}", [
            f"{base}{sup(m)} means {m} factors of {base}: {times(base, m)}.",
            f"{base}{sup(k)} means {k} factors of {base}: {times(base, k)}.",
            f"Together there are {m} + {k} = {m + k} factors, so {base}{sup(m)} × {base}{sup(k)} = {base}{sup(m + k)}.",
        ])  # fmt: skip
    if kind == "powers_divide":
        if k > m:
            return None
        last = (
            f"Every factor cancels and nothing is left but 1. So {base}{sup(m)} ÷ {base}{sup(k)} = 1 = {base}⁰."
            if m == k else
            f"{m - k} factors are left, so {base}{sup(m)} ÷ {base}{sup(k)} = {base}{sup(m - k)}."
        )  # fmt: skip
        return Visual(kind, params, f"{base}{sup(m)} ÷ {base}{sup(k)}", [
            f"{base}{sup(m)} is {m} factors of {base} on top. {base}{sup(k)} is {k} factors of {base} below.",
            f"Cancel {k} pair{'s' if k != 1 else ''} of factors, one from the top with one from the bottom.",
            last,
        ])  # fmt: skip
    if kind == "powers_nested":
        return Visual(kind, params, f"({base}{sup(m)}){sup(k)}", [
            f"({base}{sup(m)}){sup(k)} means {k} group{'s' if k != 1 else ''} of {base}{sup(m)}.",
            f"Each group has {m} factors of {base}.",
            f"{k} groups of {m} factors is {k} × {m} = {k * m} factors, so ({base}{sup(m)}){sup(k)} = {base}{sup(k * m)}.",
        ])  # fmt: skip
    if kind == "power_ladder":
        return Visual(kind, params, f"Powers of {base}, going down", [
            f"Each step down divides by {base}: {base}⁴ = {base ** 4}, {base}³ = {base ** 3}, {base}² = {base ** 2}, {base}¹ = {base}.",
            f"One more step down: {base} ÷ {base} = 1, so {base}⁰ = 1.",
            f"The pattern keeps going: 1 ÷ {base} = 1/{base}, so {base}⁻¹ = 1/{base}. Then {base}⁻² = 1/{base ** 2}.",
        ])  # fmt: skip
    if kind == "add_squares":
        a, b = params["a"], params["b"]
        if a > b:
            return None
        first, second, total = a * a, b * b, a * a + b * b
        side = isqrt(total)
        works = side * side == total
        if a == b:
            joined = (
                f"Put the two squares side by side. Together they make a rectangle, {a} rows with "
                f"{2 * a} tiles in each row. That is {first} + {second} = {total} tiles, and a rectangle is not a square."
            )  # fmt: skip
        else:
            joined = (
                "Put the two squares side by side. Together they make an uneven shape, not a "
                f"square and not even a rectangle. That is {first} + {second} = {total} tiles."
            )
        if works:
            rearranged = (
                f"Can the {total} tiles be rearranged into one square? Yes: {total} = {side}², so "
                f"{a}² + {b}² = {side}². Here {a}, {b}, {side} is a Pythagorean triplet."
            )
            contrast = "It does not always work. 2² + 3² = 4 + 9 = 13, and 13 is not a square."
        else:
            rearranged = (
                f"Can the {total} tiles be rearranged into one square? A {side} × {side} square "
                f"uses {side * side} tiles and the next one, {side + 1} × {side + 1}, needs "
                f"{(side + 1) ** 2}. {total} is in between, so {total - side * side} tiles are left over."
            )  # fmt: skip
            contrast = "But it can work. 3² + 4² = 9 + 16 = 25 = 5², so those tiles do make a 5 × 5 square."
        return Visual(kind, params, f"Adding {a}² and {b}²", [
            f"{a}² is a {a} × {a} square of {first} tiles. {b}² is a {b} × {b} square of {second} tiles.",
            joined, rearranged, contrast,
        ])  # fmt: skip
    if kind == "subtract_squares":
        a, b = params["a"], params["b"]
        if b >= a:
            return None
        whole, corner = a * a, b * b
        left = whole - corner
        root = isqrt(left)
        if root * root == left:
            last = (
                f"Is {left} a square? Here yes: {left} = {root}². It does not always work: "
                "4² − 3² = 16 − 9 = 7, and 7 is not a square."
            )
        else:
            last = (
                f"Is {left} a square? Not here: it is between {root}² = {root * root} and "
                f"{root + 1}² = {(root + 1) ** 2}. Sometimes it does work: 5² − 3² = 25 − 9 = 16 = 4²."
            )  # fmt: skip
        return Visual(kind, params, f"Taking {b}² away from {a}²", [
            f"Start with a {a} × {a} square: {whole} tiles.",
            f"Take a {b} × {b} square ({corner} tiles) away from one corner. {whole} − {corner} = {left} tiles are left, in an L shape.",
            f"Cut the L into two strips and fit them side by side. They make a {a - b} by {a + b} rectangle: {a - b} × {a + b} = {left}. So {a}² − {b}² = ({a} − {b}) × ({a} + {b}).",
            last,
        ])  # fmt: skip
    if kind == "peel_layers":
        total = n * n
        steps = [
            f"Think of {total} tiles as a {n} × {n} square made of L-shaped layers. "
            f"Starting from the corner, the layers have 1, 3, 5, 7 and so on tiles."
        ]
        for k in range(1, n + 1):
            left = total - k * k
            steps.append(
                f"Take away layer {k}: {2 * k - 1} tile{'s' if k > 1 else ''}. "
                f"{total} − {k * k} = {left} tiles are left."
            )
        steps.append(
            f"After taking away {n} odd numbers (1 + 3 + 5 + … + {2 * n - 1} = {total}) nothing is left. "
            f"So {total} = {n}², and {n} layers is the square root."
        )
        return Visual(kind, params, f"Taking odd numbers away from {total}", steps)
    if kind == "square_numbers":
        steps = [
            f"{k} × {k} = {k * k}: " + (
                "one tile." if k == 1 else f"{k} rows with {k} tiles in each row make a square."
            )
            for k in range(1, n + 1)
        ]  # fmt: skip
        listed = ", ".join(str(k * k) for k in range(1, n + 1))
        steps.append(f"{listed} are square numbers. Each one is a number multiplied by itself.")
        return Visual(kind, params, "Square numbers", steps)
    if kind == "power_meaning":
        return Visual(kind, params, f"What {base}{sup(m)} means", [
            f"In {base}{sup(m)}, the {base} is the base and the small {m} is the exponent.",
            f"The exponent says how many factors of the base to multiply: {times(base, m)}.",
            f"{times(base, m)} = {base ** m}, so {base}{sup(m)} = {base ** m}.",
        ])  # fmt: skip
    return None


def _numbers_in(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def shown_numbers(visual: Visual) -> set[str]:
    return _numbers_in(visual.title + " " + " ".join(visual.steps))


def numbers_asked(message: str) -> set[str]:
    """The numbers a question is about, without its exponents: "What is 7²?" is about 7."""
    return _numbers_in(re.sub(r"\^\s*-?\d+", " ", _plain(message)))


def keep_the_answer_private(visual: Visual, protected: set[str]) -> Visual | None:
    """Return the picture, or a picture of the same kind with a different example if the first
    one would show a number the learner is still working out."""
    if not protected or not shown_numbers(visual) & protected:
        return visual
    for params in ALTERNATIVES.get(visual.kind, []):
        other = build(visual.kind, params)
        if other is not None and not shown_numbers(other) & protected:
            return Visual(other.kind, other.params, other.title, other.steps, swapped=True)
    return None


# ---- choosing a picture without an AI model --------------------------------------------------
_SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def _plain(text: str) -> str:
    """Lower case, with × as x and a run of superscript digits written as ^digits (12² → 12^2)."""
    text = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", lambda m: "^" + m.group().translate(_SUPERSCRIPTS), text)
    return text.lower().replace("×", "x").replace("−", "-")


def _ints(numbers: tuple[Decimal, ...]) -> list[int]:
    return [int(n) for n in numbers if n == n.to_integral_value() and n >= 0]


def _first(values: list[int], lo: int, hi: int) -> int | None:
    return next((v for v in values if lo <= v <= hi), None)


def _detect(
    message: str, numbers: tuple[Decimal, ...], allowed: frozenset[str], fallback_n: int | None
) -> Visual | None:  # fmt: skip
    """Pick a picture for what the text is about. None if nothing fits."""
    asked = _plain(message)
    text = asked
    ints = _ints(numbers)

    def make(kind: str, **params: int) -> Visual | None:
        return build(kind, params) if kind in allowed else None

    pairs = [(int(b), int(e)) for b, e in re.findall(r"(\d+)\s*\^\s*(-?\d+)", asked)]
    negative = bool(
        re.search(r"negative exponent|negative power|\^\s*-|\^\s*0\b|zero power|power 0", asked)
    )
    words = bool(
        re.search(r"exponent|same base|power of a|powers of|laws? of|indices|index", asked)
    )
    squares_of = [int(b) for b, e in pairs if e == 2]
    same_size = bool(
        re.search(r"identical|same size|same sized|equal squares|two equal|same square", asked)
    )
    if (
        "root" not in asked
        and "add up" not in asked
        and re.search(
            r"(add|adding|added|sum of|plus|combine|put|putting|place|placing|join|joining|stick|"
            r"together)\W+(?:\w+\W+){0,4}?squares?\b"
            r"|squares?\W+(?:\w+\W+){0,3}?side by side|side by side\W+(?:\w+\W+){0,3}?squares?\b"
            r"|square plus square|\^2\s*\+\s*\d+\s*\^2"
            r"|(?:add|adding|added|sum of|plus|combine|join)\W+\d+\s*\^2\W+(?:and|plus)\W+\d+\s*\^2",
            asked,
        )
    ):
        if len(squares_of) >= 2:
            a, b = sorted(squares_of[:2])
        elif sized := re.search(r"(\d+)\s*(?:by|x)\s*(\d+)\s*squares?", asked):
            a = b = min(max(int(sized.group(1)), 1), 8)
        elif same_size:
            a = b = 3
        else:
            a, b = 2, 3
        return make("add_squares", a=a, b=b)
    if "root" not in asked and re.search(
        r"(subtract|subtracting|minus|difference of|take away|take off)\W+(?:(?:two|2|any|the|a)\W+)?squares?\b"
        r"|\^2\s*-\s*\d+\s*\^2"
        r"|(?:subtract|subtracting|take away|difference of)\W+\d+\s*\^2\W+(?:and|from|minus)\W+\d+\s*\^2",
        asked,
    ):
        hi, lo = sorted(squares_of[:2], reverse=True) if len(squares_of) >= 2 else (5, 3)
        return make("subtract_squares", a=hi, b=lo)
    # One small power on its own (12², 3³) is a square or a cube. Real exponent questions use the
    # words, two or more powers, a negative or zero power, or a big exponent.
    if (words or len(pairs) >= 2 or negative or any(e >= 4 for _, e in pairs)) and (
        {"powers_multiply", "powers_divide", "powers_nested"} & allowed
    ):
        if len(pairs) > 1 and pairs[0][0] != pairs[1][0]:
            return None  # powers of different bases: no picture rather than one for other numbers
        same = len(pairs) > 1 and pairs[0][0] == pairs[1][0]
        base = pairs[0][0] if pairs and 2 <= pairs[0][0] <= 10 else 2
        m = pairs[0][1] if pairs and 1 <= pairs[0][1] <= 6 else 3
        k = pairs[1][1] if same and 0 <= pairs[1][1] <= 6 else 2
        if re.search(r"power of a power|\)\s*\^|nested", asked):
            return make("powers_nested", base=base, m=min(m, 5), k=min(k, 4) or 2)
        if (
            re.search(r"negative exponent|negative power|\^\s*-", asked)
            and "power_ladder" in allowed
        ):
            return make("power_ladder", base=base)
        if re.search(r"zero power|\^\s*0\b|power 0", asked):
            return make("powers_divide", base=base, m=max(m, 2), k=max(m, 2))
        if re.search(r"divid|÷|quotient|subtract the exponents", asked) or "÷" in message:
            top = max(m, k, 2)
            low = min(m, k) if same and min(m, k) < top else top - 1
            return make("powers_divide", base=base, m=min(top, 6), k=min(max(low, 1), 6))
        if (
            len(pairs) <= 1
            and "power_meaning" in allowed
            and not re.search(
                r"multipl|divid|same base|law|rule|add|subtract|product|quotient|\bx\b", asked
            )
        ):
            return make("power_meaning", base=base, m=min(max(m, 1), 6))
        return make("powers_multiply", base=base, m=min(m, 5), k=min(k, 5) or 2)
    if ("odd" in asked or re.search(r"1,? (then )?3,? (then )?5", asked)) and re.search(
        r"take away|taking away|taken away|take out|subtract|remov|peel|reach 0|reach zero|"
        r"nothing (is )?left|l-?shape",
        asked,
    ):
        side = next((isqrt(v) for v in ints if v >= 4 and isqrt(v) ** 2 == v and v <= 225), None)
        return make("peel_layers", n=side or _first(ints, 2, 15) or 5)
    if re.search(r"cube root|cube|cubed|\^\s*3\b", asked) and "cube_layers" in allowed:
        n = _first(ints, 2, 6) or (fallback_n if fallback_n and 2 <= fallback_n <= 6 else 4)
        return make("cube_layers", n=n)
    if re.search(r"prime factor|factor tree|factoris|prime", asked) and "factor_tree" in allowed:
        return make("factor_tree", n=_first(ints, 4, 1000) or 36)
    if re.search(r"square root|root of|root", asked) or "√" in message:
        big = _first(ints, 2, 400)
        if big and isqrt(big) ** 2 != big and "number_line" in allowed:
            return make("number_line", n=big)
        if big and isqrt(big) ** 2 == big and isqrt(big) <= 15:
            return make("root_tiles", n=isqrt(big))
        return make("root_tiles", n=_first(ints, 2, 15) or 6)
    if re.search(r"perfect square|square number|is \d+ a square|a square or not", asked):
        big = _first(ints, 4, 2000)
        if big and "prime_pairs" in allowed and not re.search(r"what is a|what are", asked):
            return make("prime_pairs", n=big)
        if "square_numbers" in allowed:
            return make("square_numbers", n=5)
    if re.search(
        r"new tiles|more tiles|grow|bigger square|next square|corner|one more row|n \+ n \+ 1|2n",
        text,
    ):
        return make("square_growth", n=_first(ints, 1, 14) or fallback_n or 5)
    if re.search(r"odd number|odd layers", text):
        return make("odd_layers", n=_first(ints, 2, 10) or 5)
    if re.search(r"x ?2\b|times 2|double|\bn x 2\b|squared|square|\^2", text):
        n = _first(ints, 3, 15) or (fallback_n if fallback_n and fallback_n >= 3 else 6)
        return make("square_vs_double", n=n)
    return None


# Words that name something to draw. A question that uses one has already chosen its topic, so the
# reply is not asked to choose another (a Grade 7 question about factor trees stays without one).
_TOPIC_WORDS = re.compile(
    r"square|root|cube|prime|factor|exponent|power|\^|√|tile|odd|corner|grow", re.I
)


def _default(
    allowed: frozenset[str], context: str, numbers: tuple[Decimal, ...], fallback_n: int | None
) -> Visual | None:  # fmt: skip
    """A doubt that names nothing still gets the picture of what the learner is studying."""
    text = _plain(context)
    ints = _ints(numbers)

    def make(kind: str, **params: int) -> Visual | None:
        return build(kind, params) if kind in allowed else None

    if re.search(r"cube", text) and "cube_layers" in allowed:
        return make("cube_layers", n=_first(ints, 2, 6) or 3)
    if re.search(r"exponent|power|index|indices|\^", text) and "power_meaning" in allowed:
        return make("power_meaning", base=2, m=_first(ints, 1, 6) or 4)
    if re.search(r"prime|factor", text) and "factor_tree" in allowed:
        return make("factor_tree", n=_first(ints, 4, 1000) or 36)
    if re.search(r"root", text) and "root_tiles" in allowed:
        return make("root_tiles", n=_first(ints, 2, 15) or fallback_n or 6)
    return (
        make("square_growth", n=_first(ints, 1, 14) or fallback_n or 5)
        or make("cube_layers", n=3)
        or make("power_meaning", base=2, m=4)
        or make("factor_tree", n=36)
    )


def rule_based(
    message: str,
    reply: str,
    numbers: tuple[Decimal, ...],
    allowed: frozenset[str],
    fallback_n: int | None,
    context: str = "",
    item_prompt: str = "",
) -> Visual | None:
    """Pick a picture for a doubt. The question decides it. If the question names nothing (just
    "why?") but asks for an explanation, what the reply explains decides it. If that names
    nothing either, the picture is the one for the lesson the learner is on, so every doubt
    gets one. The caller swaps in a different example whenever the first would give away an
    answer the learner is still working out."""
    found = _detect(message, numbers, allowed, fallback_n)
    if found is None and item_prompt and not _TOPIC_WORDS.search(_plain(message)):
        # A question about taking odd numbers away from a square is drawn as layers being
        # taken away, whatever the doubt is called.
        from_item = _detect(
            item_prompt, tuple(Decimal(n) for n in re.findall(r"\d+", item_prompt)), allowed, None
        )
        found = from_item if from_item and from_item.kind == "peel_layers" else None
    if found is None and not _TOPIC_WORDS.search(_plain(message)):
        found = _detect(reply, numbers, allowed, fallback_n)
    if found is None and not _TOPIC_WORDS.search(_plain(message)):
        found = _default(allowed, context, numbers, fallback_n)
    return found
