"""Every row of `lab/cards` proves itself: its own cases, taken from its card, refuse the row with
any of its numbers one step away, and with its exit, its stop or a filter left out."""

import tomllib
from collections.abc import Iterator
from copy import deepcopy
from typing import Any

import pytest

from lab.card_rows import CARDS, Row
from lab.spec import Spec

OFF = {"exit": "no_exit", "stop": "no_stop", "filter": "no_filter"}
#: numbers this test does not step: a level of nought is the card's own word "positive"
FIXED = {"over", "share", "divide", "in"}
#: the row this test does not hold: g2549 is not judged yet
HELD = {"g2549"}
ROWS = sorted(path.stem for path in CARDS.glob("*.toml") if path.stem not in HELD)


def _raw(card: str) -> dict[str, Any]:
    """The row's file as it is read."""
    return tomllib.loads((CARDS / f"{card}.toml").read_text(encoding="utf-8"))


def _numbers(part: Any, at: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    """Where each whole number of a part stands."""
    if isinstance(part, dict | list):
        for key, value in part.items() if isinstance(part, dict) else enumerate(part):
            if key not in FIXED:
                yield from _numbers(value, (*at, key))
    elif type(part) is int:
        yield at


def _others(raw: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """The row with one number a step off, or one part of its rule left out."""
    rule = {part: raw[part] for part in ("params", "each", "when", "score", "gate") if part in raw}
    for path in _numbers(rule):
        for step in (-1, 1):
            other = deepcopy(raw)
            *into, last = path
            place: Any = other
            for key in into:
                place = place[key]
            place[last] += step
            yield f"{path} {step:+}", other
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
def test_a_row_passes_its_cards_test_and_no_number_or_step_of_it_can_be_left_out(card: str) -> None:
    """The row stands as written, says what its signals read, and falls with any part changed."""
    raw = _raw(card)
    assert Row.parse(card, raw).name == card
    assert raw["prices"] in {"as_traded", "with_dividends"}
    for what, other in _others(raw):
        with pytest.raises(ValueError, match=card):
            assert not Row.parse(card, other), f"{card} stands with {what}"


def test_each_row_trades_its_cards_own_fund_and_vti_never_stands_for_spy() -> None:
    """The author's ticker, or the closest fund held where he named an index or none."""
    funds = {card: _raw(card)["lines"] for card in ROWS}
    assert not [card for card, lines in funds.items() if "VTI" in lines]
    spy = "g1417 g70 g2148 g2151 g2156 g2067 g2147 g74 g72 T4-33 g411 g368 g2748 T5-1b".split()
    named = dict.fromkeys(spy, ["SPY"]) | dict.fromkeys(["g2152", "T2-20"], ["QQQ"])
    named |= dict.fromkeys(["g724", "g2343", "g2344", "g2715"], ["GLD"]) | {"g2389": ["IEF"]}
    named |= {"g1405": ["SPY", "GLD"], "g1543": ["SPY", "EFA", "IEF", "DBC", "IYR"]}
    assert {card: funds[card] for card in named} == named


def test_g70_leaves_today_out_of_its_average_at_the_cards_own_three_days() -> None:
    """The card's T = 3: 11.2 is over 11, the mean of the three before it, and under 11.4, the mean
    with itself in. The row's blocks hold today's close too, so its 200 is written 201."""
    closes = [10, 10, 10, 13, 11.2, 9]
    row = {part: _raw("g70")[part] for part in ("entry", "exit", "stop", "filter")}
    case = {"bars": [[c, c, c] for c in closes], "wants": [0, 0, 0, 1, 1, 0]}
    three = {"name": "g70", "source": "its card", "cases": [case], **row}
    assert Spec.parse(three | {"params": {"entry": {"n": 4}, "exit": {"n": 4}}})
    with pytest.raises(ValueError, match="gives"):
        Spec.parse(three | {"params": {"entry": {"n": 3}, "exit": {"n": 3}}})
