import random

from app.features.engine import traps
from app.features.engine.concepts import DIAGNOSE, SPECS


def test_trap_numbers_make_every_mistake_tempting_and_distinct() -> None:
    rng = random.Random(5)
    for cid in traps.TEMPTING:
        got = [traps.pick(cid, sp, rng) for sp in (1, 2, 3)]
        assert sum(1 for p in got if p) >= 2, cid
        for p in got:
            assert p is None or (traps.ok(cid, p) and traps.mistakes(cid, p)), cid


def test_every_trap_kind_over_many_seeds() -> None:
    for cid in traps.TEMPTING:
        assert traps.has(cid)
        found = 0
        for spice in (1, 2, 3):
            for seed in range(40):
                p = traps.pick(cid, spice, random.Random(seed))
                if p is None:
                    continue
                found += 1
                assert traps.ok(cid, p)
                mistakes = traps.mistakes(cid, p)
                assert mistakes and set(mistakes) <= set(DIAGNOSE[cid])
                for m in mistakes:
                    assert SPECS[cid].wrong(p)[m] != SPECS[cid].answer(p)
                    assert traps.said(cid, m)
                again = traps.pick(cid, spice, random.Random(seed), avoid=p)
                assert again != p
        assert found, cid


def test_said_falls_back_to_the_diagnosis() -> None:
    assert traps.said("sq_area", "doubled") == "double the side instead of squaring it"
    assert traps.said("int_div", "sign_flip") == "mix up the sign rule for dividing"
    assert traps.said("int_div", "nothing") == "mix up one step"
    assert not traps.has("ai_multi")
