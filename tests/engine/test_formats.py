"""Every question format, over every kind of question, keeps the rules in formats.py."""

import json
import random
import re
from collections.abc import Iterator
from typing import Any

import pytest

from app.features.engine import formats
from app.features.engine.concepts import SPECS

KINDS = [k for k in SPECS if k != "ai_multi"]
SEEDS = range(20)
# the only fields a screen may receive: none of them holds the answer or the reason
PUBLIC_KEYS = {
    "id",
    "format",
    "idea",
    "tag",
    "prompt",
    "ask",
    "options",
    "items",
    "left",
    "right",
    "lines",
    "blank",
    "line",
    "picture",
    "label",
}


def _items(kind: str, fmt: str) -> Iterator[dict[str, Any]]:
    for seed in SEEDS:
        it = formats.make(fmt, kind, random.Random(seed))
        if it is not None:
            yield it


def _wrong(it: dict[str, Any]) -> Any:
    fmt, ans = it["format"], it["_answer"]
    if fmt in ("choice", "asn", "tf", "odd"):
        return next(o for o in it["options"] if o != ans)
    if fmt in ("number", "fill"):
        return ans + 1
    if fmt == "place":
        return float(ans) + 1
    if fmt == "order":
        return list(reversed(ans))
    keys = list(ans)
    values = [ans[k] for k in keys]
    return dict(zip(keys, values[1:] + values[:1], strict=True))


def _check_public(it: dict[str, Any]) -> None:
    pub = formats.public(it)
    assert not any(k.startswith("_") for k in pub)
    assert set(pub) <= PUBLIC_KEYS
    assert pub["label"] == formats.LABEL[it["format"]]
    text = json.dumps(pub, ensure_ascii=False)
    assert it["_why"] not in text
    if it["format"] == "fill":  # the blanked number must be nowhere on the page
        a = str(it["_answer"]).replace("-", "")
        page = " ".join([pub["prompt"], *pub["lines"]])
        assert not re.search(rf"(?<![\d.]){re.escape(a)}(?![\d.])", page.replace("−", ""))
    if it["format"] == "order":
        assert pub["items"] != it["_answer"]  # never already in order


@pytest.mark.parametrize("fmt", list(formats.FORMATS))
@pytest.mark.parametrize("kind", KINDS)
def test_every_kind_and_format(kind: str, fmt: str) -> None:
    for it in _items(kind, fmt):
        _check_public(it)
        right = formats.mark(it, it["_answer"])
        assert right["ok"] is True and right["why"] and right["answer"], (it, right)
        wrong = formats.mark(it, _wrong(it))
        assert wrong["ok"] is False and wrong["why"] and wrong["answer"], (it, wrong)


def test_every_format_is_made_for_every_chapter() -> None:
    made = {(formats.chapter(k), f) for k in KINDS for f in formats.FORMATS for _ in _items(k, f)}
    for ch in ("int", "sq", "co"):
        for f in ("choice", "asn", "order", "match", "odd"):
            assert (ch, f) in made, (ch, f)
    for ch in ("int", "sq"):
        assert {(ch, "place"), (ch, "fill"), (ch, "number")} <= made


def test_make_returns_none_where_a_format_does_not_suit() -> None:
    rng = random.Random(1)
    assert formats.make("place", "co_read", rng) is None
    assert formats.make("number", "co_read", rng) is None
    assert formats.make("number", "nothing", rng) is None
    assert formats.make("no such format", "sq_area", rng) is None
    assert formats.make("order", "other", rng) is None


def test_an_option_index_and_loose_typing_are_accepted() -> None:
    it = formats.make("choice", "sq_area", random.Random(2))
    assert it is not None
    assert formats.mark(it, str(it["options"].index(it["_answer"])))["ok"]
    assert formats.mark(it, f"  {it['_answer']} ")["ok"]


def test_unusable_answers_are_not_counted() -> None:
    rng = random.Random(4)
    order = formats.make("order", "int_add", rng)
    number = formats.make("number", "sq_area", rng)
    match = formats.make("match", "sq_area", rng)
    place = formats.make("place", "sq_area", rng)
    odd = formats.make("odd", "sq_area", rng)
    assert order and number and match and place and odd
    assert "error" in formats.mark(order, order["_answer"][:2])
    assert "error" in formats.mark(number, "banana")
    assert "error" in formats.mark(number, None)
    assert "error" in formats.mark(match, {})
    assert "error" in formats.mark(place, "banana")
    assert "error" in formats.mark(odd, "banana")
    assert formats.mark({"format": "?", "_answer": 1}, 1) == {"error": "unknown question"}


def test_order_and_match_report_how_many_parts_are_right() -> None:
    order = formats.make("order", "sq_area", random.Random(3))
    assert order is not None
    right = order["_answer"]
    res = formats.mark(order, "|".join([right[1], right[0], *right[2:]]))
    assert res["parts"] == [2, 4] and res["correct"] == right and res["tip"]


def test_store_gives_a_second_try_then_the_answer() -> None:
    st = formats.Store()
    it = formats.make("number", "sq_area", random.Random(5))
    assert it is not None
    pub = st.put(it)
    assert not any(k.startswith("_") for k in pub)
    assert "error" in st.mark(pub["id"], "banana")  # not counted as a try
    r1 = st.mark(pub["id"], it["_answer"] + 3)
    assert r1["ok"] is False and r1["retry"] and "why" not in r1 and "answer" not in r1
    r2 = st.mark(pub["id"], it["_answer"] + 3)
    assert r2["ok"] is False and r2["why"] and str(it["_answer"]) in r2["answer"]
    assert "error" in st.mark(pub["id"], it["_answer"])  # done: no fishing afterwards
    assert "error" in st.mark("missing", 1)


def test_store_right_first_time_and_keeps_only_the_newest_sixty() -> None:
    st = formats.Store()
    rng = random.Random(6)
    items = [formats.make("number", "sq_area", rng) for _ in range(61)]
    for i, it in enumerate(items):
        assert it is not None
        it["id"] = f"q{i}"
        st.put(it)
    assert len(st.items) == 60 and "q0" not in st.items
    last = items[-1]
    assert last is not None
    assert st.mark("q60", last["_answer"])["ok"] is True
    assert "q60" not in st.items


@pytest.mark.parametrize(
    "kinds",
    [
        ["int_add", "int_sub", "int_mul"],
        ["sq_area", "sq_root", "sq_grow"],
        ["co_read", "co_plot", "co_mid"],
    ],
)
def test_mix_gives_the_asked_length_in_different_styles(kinds: list[str]) -> None:
    for seed in SEEDS:
        items = formats.mix(kinds, 6, random.Random(seed))
        assert len(items) == 6
        styles = {i["format"] for i in items}
        assert len(styles) >= 3 and styles & set(formats.VARIETY), styles
        assert all(i["asked_for"] in kinds for i in items[1:])
