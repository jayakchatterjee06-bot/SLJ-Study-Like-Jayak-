"""The bank of tricky claims: every claim's evidence is re-checked, and bad evidence drops a claim."""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from app.features.engine import bank

GOOD: dict[str, Any] = {
    "g": 7,
    "kind": "tf",
    "claim": "x",
    "answer": "True",
    "checks": ["(-2)*(-3) == 6"],
    "why": "y",
}


def test_every_bank_claim_checks_out() -> None:
    assert len(bank.BANK) >= 25
    for x in bank.BANK:
        assert x["checks"], x["claim"]
        assert all(bank.holds(c) for c in x["checks"]), x["claim"]
        assert bank._valid(x), x["claim"]


def test_no_built_in_claim_is_dropped_on_load() -> None:
    assert bank.BANK[: len(bank.COUNTER)] == bank.COUNTER


def test_every_named_verifier_holds() -> None:
    for name in bank.VERIFY:
        assert bank.holds(f"@{name}"), name


@pytest.mark.parametrize(
    ("true_check", "false_check"),
    [
        ("2 + 2 == 4", "2 + 2 == 5"),
        ("3 != -2", "3 != 3"),
        ("-8 < -3", "-3 < -8"),
        ("5 + 3 > 5", "5 + (-3) > 5"),
        ("3 <= 3", "4 <= 3"),
        ("3 >= 3", "2 >= 3"),
        ("  sqrt(9+16) == 5  ", "sqrt(9) + sqrt(16) == 5"),
        ("(−2)×(−3) > 0", "(−2)×(−3) < 0"),
    ],
)
def test_holds_accepts_true_checks_and_rejects_false_ones(
    true_check: str, false_check: str
) -> None:
    assert bank.holds(true_check)
    assert not bank.holds(false_check)


@pytest.mark.parametrize(
    "check",
    ["@nope", "", "2 + 2", "x == 1", "1 == y", "__import__('os')", "__import__('os') == 1"],
)
def test_holds_rejects_what_it_cannot_check(check: str) -> None:
    assert not bank.holds(check)


def test_valid_rejects_bad_claims() -> None:
    assert bank._valid(GOOD)
    assert not bank._valid({**GOOD, "checks": ["(-2)*(-3) == -6"]})  # wrong evidence
    assert not bank._valid({**GOOD, "checks": ["1 == 1", "1 == 2"]})
    assert not bank._valid({**GOOD, "checks": []})
    assert not bank._valid({**GOOD, "checks": ["__import__('os')"]})  # never evaluated as code
    assert not bank._valid({**GOOD, "answer": "Maybe"})
    assert not bank._valid({**GOOD, "kind": "other"})
    assert not bank._valid(
        {**GOOD, "kind": "asn"}
    )  # "True" is not an always/sometimes/never answer
    assert not bank._valid({**GOOD, "claim": ""})
    assert not bank._valid({**GOOD, "why": ""})
    assert not bank._valid({**GOOD, "g": 5})


def test_dec() -> None:
    assert bank.dec(Decimal("5")) == "5"
    assert bank.dec(Decimal("5.00")) == "5"
    assert bank.dec(Decimal("0.25")) == "0.25"
    assert bank.dec(Decimal("-3")) == "−3"
    assert bank.dec(-7) == "−7"


def test_bank_extra_file_is_rechecked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    good = {
        "g": 8,
        "kind": "tf",
        "claim": "Seven squared is 49.",
        "answer": "True",
        "checks": ["7*7 == 49"],
        "why": "7 × 7 = 49.",
        "idea": "sq_area",
    }
    bad = {**good, "claim": "Seven squared is 14.", "checks": ["7*7 == 14"]}
    repeat = {**good, "claim": "SEVEN SQUARED IS 49."}
    built_in = {**good, "claim": bank.BANK[0]["claim"]}
    extra = tmp_path / "bank_extra.json"
    extra.write_text(json.dumps([good, bad, repeat, built_in, "junk"]), encoding="utf-8")
    monkeypatch.setattr(bank, "EXTRA", extra)
    loaded = bank.load()
    assert loaded[len(bank.COUNTER) :] == [{**good, "authored": True}]


@pytest.mark.parametrize("content", [None, "not json", '{"claim": "not a list"}'])
def test_missing_or_broken_extra_file_leaves_the_built_in_claims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, content: str | None
) -> None:
    extra = tmp_path / "bank_extra.json"
    if content is not None:
        extra.write_text(content, encoding="utf-8")
    monkeypatch.setattr(bank, "EXTRA", extra)
    assert bank.load() == bank.COUNTER
