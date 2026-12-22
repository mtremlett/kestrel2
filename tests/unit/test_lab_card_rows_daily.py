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


def test_funds_judged_alone_at_quarter_ends_are_not_asked_in_between() -> None:
    """`when` is a setting like any other: SPY falls under its mean in April, a quarter's first."""
    raw = deepcopy(EACH) | {"when": "quarter_end"}
    raw["cases"][0]["closes"] = {"SPY": [100, 100, 110, 90, 90, 80], "IEF": [100] * 6}
    raw["cases"][0]["wants"] = ["", "", "SPY", "SPY", "SPY", ""]
    assert Row.parse("g1543", raw)
    with pytest.raises(ValueError, match="case 0 holds"):
        Row.parse("g1543", raw | {"when": "month_end"})


def test_a_tie_goes_to_the_fund_held_unless_the_card_gives_it_to_the_first_listed() -> None:
    """Both gain a tenth in the third month; IEF alone had gained by the second."""
    raw: dict[str, Any] = {
        "card": "momentum-rank/made-up.md",
        "card_sha256": "0",
        "lines": ["SPY", "IEF"],
        "when": "month_end",
        "fill": "same_close",
        "score": {"months": 1},
        "pick": {"top": 1},
        "cases": [
            {
                "first": "2019-01",
                "closes": {"SPY": [100, 100, 200], "IEF": [100, 200, 400]},
                "wants": ["", "IEF", "IEF"],
            }
        ],
    }
    assert Row.parse("tie", raw).keeps is True  #: SPY doubled, and so did IEF, held
    listed = raw | {"pick": {"top": 1, "ties": "listed"}}
    with pytest.raises(ValueError, match="case 0 holds"):
        Row.parse("tie", listed)
    listed["cases"] = [{**raw["cases"][0], "wants": ["", "IEF", "SPY"]}]
    assert Row.parse("tie", listed).keeps is False
    with pytest.raises(ValueError, match="ties"):
        Row.parse("tie", raw | {"pick": {"top": 1, "ties": "lots"}})


def test_a_window_may_count_the_sessions_held_and_not_those_planned() -> None:
    """New York shut without warning on 2 January 2007: the third session held is the 5th, the third
    planned the 4th, the day before counting back from the turn the same in both."""
    window = {"anchor": "month_end", "from": -2, "to": 3}
    raw: dict[str, Any] = {
        "card": "calendar/made-up.md",
        "card_sha256": "0",
        "lines": ["SPY"],
        "when": {"window": {**window, "counts": "held"}},
        "fill": "same_close",
        "cases": [
            {"from": "2006-12-15", "to": "2007-01-19", "trades": ["2006-12-28", "2007-01-05"]}
        ],
    }
    assert Row.parse("turn", raw)
    with pytest.raises(ValueError, match="2007-01-04"):
        Row.parse("turn", raw | {"when": {"window": window}})
    with pytest.raises(ValueError, match="counts"):
        Row.parse("turn", raw | {"when": {"window": {**window, "counts": "guessed"}}})


def test_the_cards_own_blocks_are_in_the_one_list_a_row_may_name() -> None:
    """A part written for a card is of no use while the spec book cannot find it."""
    assert {"fresh_low", "outside_run", "low_turns_up"} <= set(BLOCKS)


@pytest.mark.parametrize("card", [DOUBLE_7, EACH])
def test_a_day_a_line_has_no_bar_for_is_refused_by_date_and_never_read_as_be_flat(
    card: dict[str, Any],
) -> None:
    """A hole, or a line that ends before the days do, would sell what is held and buy it back in
    silence. Before a line's first bar there is nothing to hold; a list too few is no answer."""
    row = Row.parse("two", {**card, "lines": ["SPY", "IEF"]})
    bars = _bars([100.0 + n % 9 for n in range(210)])
    days = tuple(bar.day for bar in bars)
    assert row.asked([bars, bars[5:]], days).shape == (210, 2)
    for held, lacking in ((bars[:50] + bars[51:], days[50]), (bars[:-1], days[-1])):
        with pytest.raises(ValueError, match=f"two: IEF has no bar on {lacking}"):
            row.asked([bars, held], days)
    for wrong in ([bars], [bars] * 3, [bars, []]):
        with pytest.raises(ValueError, match="two: "):
            row.asked(wrong, days)
