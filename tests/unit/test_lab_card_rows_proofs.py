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
from lab.spec import Spec, SpecRule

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


def test_each_row_trades_its_cards_own_fund_and_vti_never_stands_for_spy() -> None:
    """The author's ticker, or the closest fund held where he named an index or none."""
    funds = {card: _raw(card)["lines"] for card in ROWS}
    assert not [card for card, lines in funds.items() if "VTI" in lines]
    spy = "g1417 g70 g2148 g2151 g2156 g2067 g2147 g74 g72 T4-33 g411 g368 g2748".split()
    spy += ["T5-1b", "T5-4b", "T5-5b", "T5-6b", "T5-7"]
    named = dict.fromkeys(spy, ["SPY"]) | {"g2152": ["QQQ"]}
    named |= dict.fromkeys(["g724", "g2343", "g2344", "g2715"], ["GLD"]) | {"g2389": ["IEF"]}
    named |= dict.fromkeys(["g1543", "T5-3"], ["SPY", "EFA", "IEF", "DBC", "IYR"])
    named |= {"g1405": ["SPY", "GLD"]}
    named |= {"g2346": ["GLD"], "g3473b": ["EEM"]} | dict.fromkeys(["g2390", "g673"], ["TLT"])
    named |= dict.fromkeys(["g2706", "g3053"], ["SPY"])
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


def test_the_three_day_card_passes_its_four_cases_the_dividend_in() -> None:
    """T5-5b: in on day 207, out on day 210, which a build blind to the dividend holds through."""
    rise = _round([100 + d for d in range(205)])
    one = [*rise, *_round([303, 302, 301, 296, 298, 299])]
    assert _trades("T5-5b", one, 3.01) == [207, 210]
    assert _trades("T5-5b", one) == [207]
    broken = [*rise, (304, 302, 303), (303, 302.5, 302.8), *_round([301, 300, 299])]
    assert _trades("T5-5b", broken) == [209]
    over = [(320, 303.5, 304), (318, 303, 305), (316, 302.5, 306), (314, 302, 307)]
    assert _trades("T5-5b", [*rise[:204], *over]) == []
    assert _trades("T5-5b", _round([500 - d for d in range(250)])) == []


def test_the_percent_b_card_passes_its_two_cases_the_dividend_in() -> None:
    """T5-4b: in on day 209, out on day 212, which a build blind to the dividend holds through."""
    one = _round([*(100 + d for d in range(205)), 303, 302, 301, 300, 299, 297, 298, 299])
    assert _trades("T5-4b", one, 2.99) == [209, 212]
    assert _trades("T5-4b", one) == [209]
    assert _trades("T5-4b", _round([500 - d for d in range(250)])) == []
