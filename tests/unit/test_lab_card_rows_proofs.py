"""Every row of `lab/cards` keeps every step of its card: its own cases refuse it with its exit, its
stop or a filter left out (`test_lab_card_rows` moves its numbers), and each trades its own fund."""

import tomllib
from collections.abc import Iterator
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest

from desk.store import Bar
from lab.card_rows import CARDS, Row
from lab.spec import SpecRule

OFF = {"exit": "no_exit", "stop": "no_stop", "filter": "no_filter"}
ROWS = sorted(path.stem for path in CARDS.glob("*.toml"))


def _raw(card: str) -> dict[str, Any]:
    """The row's file as it is read."""
    return tomllib.loads((CARDS / f"{card}.toml").read_text(encoding="utf-8"))


def _others(raw: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """The row with one part of its rule left out."""
    for part, off in OFF.items():
        if raw.get(part, off) != off:
            other = deepcopy(raw) | {part: off}
            other["params"].pop(part, None)
            yield f"no {part}", other
    for n in range(len(raw.get("filters", ()))):
        other = deepcopy(raw)
        del other["filters"][n], other["params"]["filters"][n]
        yield f"no filter {n}", other


@pytest.mark.parametrize("card", ROWS)
def test_a_row_passes_its_cards_test_and_no_step_of_it_can_be_left_out(card: str) -> None:
    """The row stands as written, says what its signals read, and falls with any part left out."""
    raw = _raw(card)
    assert Row.parse(card, raw).name == card
    assert raw["prices"] in {"as_traded", "with_dividends"}
    for what, other in _others(raw):
        with pytest.raises(ValueError, match=card):
            assert not Row.parse(card, other), f"{card} stands with {what}"


def _trades(card: str, days: list[tuple[float, float, float]], paid: float = 0) -> list[int]:
    """The days, the first being 0, whose closes the row trades at, from raw highs, lows, closes; a
    dividend `paid` on day 208 or 210, as its card has it, takes its share off each bar before."""
    rule = Row.parse(card, _raw(card)).rule
    assert rule is not None
    step, holding, turned = SpecRule(rule), False, []
    ex = {3.01: 208, 2.99: 210}.get(paid, 0)
    keep = 1 - Decimal(str(paid)) / Decimal(str(days[ex - 1][2]))
    for n, day in enumerate(days):
        high, low, close = (Decimal(str(x)) * (keep if n < ex else 1) for x in day)
        now = step.step(Bar(date(2020, 1, 1) + timedelta(n), close, high, low, close, 1), holding)
        turned += [n] if now != holding else []
        holding = now
    return turned


def _round(closes: list[float]) -> list[tuple[float, float, float]]:
    """Days a point either side of their closes."""
    return [(c + 1, c - 1, c) for c in closes]


def test_the_percent_b_card_passes_its_two_cases_the_dividend_in() -> None:
    """T5-4b: in on day 209, out on day 212, which a build blind to the dividend holds through."""
    one = _round([*(100 + d for d in range(205)), 303, 302, 301, 300, 299, 297, 298, 299])
    assert _trades("T5-4b", one, 2.99) == [209, 212]
    assert _trades("T5-4b", one) == [209]
    assert _trades("T5-4b", _round([500 - d for d in range(250)])) == []
