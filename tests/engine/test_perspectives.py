import random
import re
from typing import Any

import pytest

from app.features.engine import perspectives as P
from app.features.engine.concepts import SPECS
from app.features.engine.lesson_check import sums_ok

KINDS = sorted(P.BUILDERS)


def _whole(n: int, text: str) -> re.Match[str] | None:
    return re.search(rf"(?<![\d.]){re.escape(str(n))}(?!\d|\.\d)", re.sub(r"\*+", "", text))


def _other(cid: str, rng: random.Random, own: dict[str, Any]) -> dict[str, Any]:
    """An example that is not the child's problem: none of its numbers is their answer."""
    ans = SPECS[cid].answer(own)
    parts = {abs(x) for x in (ans if isinstance(ans, tuple) else (ans,)) if isinstance(x, int)}
    for _ in range(500):
        p = SPECS[cid].pick(2, rng)
        theirs = SPECS[cid].answer(p)
        vals = [v for v in p.values() if isinstance(v, int) and not isinstance(v, bool)]
        vals += [x for x in (theirs if isinstance(theirs, tuple) else (theirs,))]
        if p != own and theirs != ans and not any(abs(v) in parts for v in vals if abs(v) >= 2):
            return p
    raise AssertionError(f"no other example for {cid} {own}")


# ---------- ported from test_explain_more.py ----------
def test_every_perspective_line_is_exact() -> None:
    rng = random.Random(11)
    for cid in P.BUILDERS:
        for sp in (1, 2, 3):
            for _ in range(30):
                for title, lines, w in P.BUILDERS[cid](SPECS[cid].pick(sp, rng)):
                    assert w["params"]["concept"] in SPECS and lines and title
                    for ln in lines:
                        assert sums_ok(ln.replace("−", "-"))[0], (cid, title, ln)


@pytest.mark.parametrize("cid", ["sq_units", "sq_area", "int_add", "co_mid"])
def test_another_way_never_repeats_until_all_are_seen_and_never_uses_the_childs_problem(
    cid: str,
) -> None:
    for seed in range(20):
        rng = random.Random(seed)
        own = SPECS[cid].pick(2, rng)
        ans = SPECS[cid].answer(own)
        titles = P.titles(cid)
        seen: list[str] = []
        for _ in range(len(titles)):
            view = P.next_one(cid, _other(cid, rng, own), seen)
            assert view is not None
            assert view["title"] not in seen, (cid, view["title"], seen)
            seen.append(view["title"])
            assert view["widget"]["params"]["concept"] in SPECS
            if isinstance(ans, int) and abs(ans) >= 10:
                assert not _whole(ans, " ".join(view["lines"])), (cid, ans, view["lines"])
        assert sorted(seen) == sorted(titles)


# ---------- every kind that has views ----------
@pytest.mark.parametrize("cid", KINDS)
def test_every_view_has_a_title_lines_and_a_picture(cid: str) -> None:
    assert P.has(cid)
    for sp in (1, 2, 3):
        for seed in range(20):
            views = P.BUILDERS[cid](SPECS[cid].pick(sp, random.Random(seed)))
            assert views
            assert len({title for title, _, _ in views}) == len(views)
            for title, lines, widget in views:
                assert title and lines and all(lines)
                assert widget["type"] and widget["mode"] in ("play", "static")
                assert widget["reveal"] == (4 if widget["mode"] == "static" else 3)
                assert widget["params"]["concept"] in SPECS
                for line in lines:
                    assert sums_ok(line.replace("−", "-"))[0], (cid, title, line)


@pytest.mark.parametrize("cid", KINDS)
def test_views_still_to_see_then_round_again(cid: str) -> None:
    example = SPECS[cid].pick(2, random.Random(0))
    titles = P.titles(cid)
    used: list[str] = []
    for i in range(len(titles)):
        view = P.next_one(cid, example, used)
        assert view is not None and view["title"] == titles[i]
        assert view["all"] == titles
        used.append(view["title"])
        assert [t for t in view["all"] if t not in used] == titles[i + 1 :]
    again = P.next_one(cid, example, used)
    assert again is not None and again["title"] == titles[0]


def test_a_kind_without_views() -> None:
    assert not P.has("nothing")
    assert P.titles("nothing") == []
    assert P.next_one("nothing", {}, []) is None


def test_co_plot_views_draw_a_plot() -> None:
    for _, _, widget in P.BUILDERS["co_plot"]({"x": 2, "y": -3}):
        assert widget["params"]["concept"] == "co_plot"
