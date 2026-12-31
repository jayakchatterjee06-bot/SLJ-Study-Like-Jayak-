"""Questions built to be impossible."""

import math
import random
import re

from app.features.engine import flaws as F


def test_every_broken_question_is_really_broken() -> None:
    rng = random.Random(9)
    for fid, b in F.BUILDERS.items():
        for _ in range(40):
            f = b(rng)
            assert f["why"] and f["hint"] and f["question"].endswith("?")
            if fid == "ends_bad":
                found = re.search(r"\*\*(\d+)\*\*", f["story"])
                assert found and int(found.group(1)) % 10 in (2, 3, 7, 8)
            if fid == "not_square":
                found = re.search(r"\*\*(\d+)\*\*", f["story"])
                assert found and math.isqrt(int(found.group(1))) ** 2 != int(found.group(1))
            if fid == "clash":
                P, A_ = map(int, re.findall(r"\*\*(\d+) cm", f["story"])[:2])
                assert (P // 4) ** 2 != A_
            if fid == "lift":
                a, b_ = map(int, re.findall(r"floor (\d+) and goes \*\*down (\d+)", f["story"])[0])
                assert a - b_ < 0
            if fid == "on_axis":
                assert re.search(r"\(0, -?\d\)|\(-?\d, 0\)", f["story"])
    for t in F.FOR_TOPIC:
        assert F.make(t, rng, [])


def test_every_builder_has_its_fields() -> None:
    rng = random.Random(1)
    with_picture = {"neg_area", "clash", "not_square", "ends_bad"}
    for fid, builder in F.BUILDERS.items():
        f = builder(rng)
        keys = {"id", "story", "question", "trap", "why", "hint"}
        assert set(f) == keys | ({"pic"} if fid in with_picture else set())
        assert f["id"] == fid and isinstance(f["trap"], int) and len(f["why"]) == 3


def test_make_prefers_unused_and_starts_counters() -> None:
    rng = random.Random(2)
    assert F.make("no_such_topic", rng, []) is None
    for _ in range(20):
        f = F.make("sq_area", rng, ["neg_area", "clash"])
        assert f and f["id"] == "ends_bad" and f["tries"] == 0 and f["hints"] == 0
    again = F.make("co_read", rng, ["on_axis"])
    assert again and again["id"] == "on_axis"
