"""Known answers for a card's daily rule written as a row, for its funds judged alone at month ends,
and for what a row says beside its rule."""

from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import numpy as np
import pytest

from desk.store import Bar
from lab import card_rows
from lab.blocks import BLOCKS
from lab.card_rows import Row

FALL = [110, 109, 108, 107, 106, 105, 104, 105, 106, 107]
DOUBLE_7: dict[str, Any] = {  #: g1417, Connors and Alvarez's Double 7's, with its card's own test
    "card": "reversal/g1417-double-7s.md",
    "card_sha256": "f6",
    "lines": ["SPY"],
    "when": "every_close",
    "fill": "same_close",
    "prices": "as_traded",
    "judged_from": "2008-01-01",
    "entry": "close_lowest_of",
    "exit": "close_highest_of",
    "stop": "no_stop",
    "filter": "close_above_average",
    "params": {"entry": {"n": 7}, "exit": {"n": 7}, "filter": {"n": 200}},
    "cases": [
        {
            "before": {"bars": 200, "close": 100},
            "closes": FALL,
            "wants": [0, 0, 0, 0, 0, 0, 1, 1, 1, 0],
        },
        {"before": {"bars": 200, "close": 200}, "closes": FALL, "wants": [0] * 10},
    ],
}
EACH: dict[str, Any] = {  #: the shape of g1543, Faber's funds each timed alone
    "card": "allocation/g1543-faber-gtaa-five-asset-timing.md",
    "card_sha256": "34",
    "lines": ["SPY", "IEF"],
    "when": "month_end",
    "fill": "same_close",
    "each": {"over_average": 3, "share": 0.2, "equal": "keep"},
    "cases": [
        {
            "first": "2019-01",
            "closes": {"SPY": [100, 100, 110, 105, 90], "IEF": [100, 100, 100, 101, 102]},
            "wants": ["", "", "SPY", "SPY IEF", "IEF"],
        }
    ],
}


def _bars(closes: list[float], first: date = date(2020, 1, 1)) -> list[Bar]:
    """A flat bar a day at each close."""
    flat = [Decimal(str(close)) for close in closes]
    return [Bar(first + timedelta(n), c, c, c, c, 1000) for n, c in enumerate(flat)]


def test_a_daily_row_is_its_cards_own_test_and_says_what_it_wants_after_each_close() -> None:
    """Double 7's: bought at the seven-day low over its average, sold at the seven-day high; its
    fund alone has the whole account, and two funds half each, each by its own bars."""
    row = Row.parse("g1417", DOUBLE_7)
    bars = _bars([100.0] * 200 + [float(c) for c in FALL])
    days = tuple(b.day for b in bars)
    assert row.asked([bars], days)[-10:, 0].tolist() == [0, 0, 0, 0, 0, 0, 1, 1, 1, 0]
    two = Row.parse("two", {**DOUBLE_7, "lines": ["SPY", "QQQ"]})
    held = two.asked([bars, _bars([100.0] * 210)], days)
    assert held[-10:].tolist() == [[w / 2, 0] for w in [0, 0, 0, 0, 0, 0, 1, 1, 1, 0]]
    assert row.warm == 200 and row.says["judged_from"] == date(2008, 1, 1)
    with pytest.raises(ValueError, match="asked by its bars"):
        row.decide(np.ones((210, 1)), days)


@pytest.mark.parametrize(
    ("moved", "why"),
    [
        ({"params": {**DOUBLE_7["params"], "entry": {"n": 6}}}, "case 0 gives"),
        ({"params": {**DOUBLE_7["params"], "filter": {"n": 9}}}, "case"),
        ({"entry": "no_such_block"}, "unknown block"),
        ({"fill": "at_lunch"}, "fill"),
        ({"prices": "adjusted"}, "prices"),
        ({"judged_from": "soon"}, "isoformat"),
        ({"sum": "half"}, "sum"),
        ({"gate": {"all": []}}, "gate"),
        ({"copies": []}, "copies"),
        ({"lines": ["SPY", "SPY"]}, "lines"),
        ({"cases": []}, "cases: none"),
        ({"cases": [{"closes": FALL, "bars": [], "wants": []}]}, "case 0"),
    ],
)
def test_a_daily_row_wrong_in_any_part_is_refused_by_name(moved: dict[str, Any], why: str) -> None:
    """The rule by its own cases, every other part by the closed list."""
    with pytest.raises(ValueError, match=f"g1417: .*{why}"):
        Row.parse("g1417", {**DOUBLE_7, **moved})


def test_a_case_may_give_whole_bars_so_a_rule_that_reads_the_open_or_the_volume_can_be_held() -> (
    None
):
    """Heavy volume is what this entry waits for, and only a whole bar can show it."""
    raw = deepcopy(DOUBLE_7) | {"entry": "highest_high_on_volume", "filter": "no_filter"}
    raw["params"] = {"entry": {"n": 2, "pct": 200}, "exit": {"n": 9}}
    raw["cases"] = [
        {
            "before": {"bars": 2, "close": 10, "beyond": 0.5},
            "bars": [[10, 11, 10, 11, 1000], [11, 12, 11, 12, 9000]],
            "wants": [0, 1],
        }
    ]
    assert Row.parse("g1", raw).rule is not None
    raw["cases"][0]["bars"][1][4] = 1000
    with pytest.raises(ValueError, match="case 0 gives"):
        Row.parse("g1", raw)


def test_each_fund_judged_alone_holds_its_fixed_share_and_a_tie_keeps_what_it_was() -> None:
    """Over the mean of its own last month ends it has its share, under it none, the rest idle."""
    row = Row.parse("g1543", EACH)
    assert row.warm == 4 * card_rows.A_MONTH
    tie = deepcopy(EACH)
    #: the last month end equals its own mean: SPY, held, stays; IEF, out, stays out
    tie["cases"][0]["closes"] = {"SPY": [100, 100, 120, 110], "IEF": [130, 100, 100, 100]}
    tie["cases"][0]["wants"] = ["", "", "SPY", "SPY"]
    assert Row.parse("g1543", tie)
    for wrong in ({"share": 0.6}, {"share": 1}, {"over_average": 1}, {"equal": "sell"}):
        with pytest.raises(ValueError, match="g1543: each"):
            Row.parse("g1543", EACH | {"each": {**EACH["each"], **wrong}})
    with pytest.raises(ValueError, match="takes no"):
        Row.parse("g1543", EACH | {"score": {"months": 3}})


def test_the_cards_own_blocks_are_in_the_one_list_a_row_may_name() -> None:
    """A part written for a card is of no use while the spec book cannot find it."""
    assert {"fresh_low", "outside_run", "low_turns_up"} <= set(BLOCKS)
