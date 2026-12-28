"""g2206's page: bought after a month that seldom rose in four years, sold after one that did."""

from datetime import date
from decimal import Decimal

import pytest

from desk import venues
from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_month_habit import MONTH_HABIT_BLOCKS, MonthHabit

FUNDS = {"g2206-UNG": "UNG", "g2206-USO": "USO", "g2206-GLD": "GLD"}  #: each row and its fund
FIRST, LAST = date(2014, 1, 2), date(2018, 12, 31)


def _held(name: str, rises: dict[int, set[int]], first: date = FIRST) -> list[str]:
    """The first and the last day held of each trade, when each named calendar month closes up in
    these years, any month not named every second year, and every other month closes down."""
    days, price, bars = venues.sessions("US", first, LAST), 1000, list[Bar]()
    for day in days:
        if bars and bars[-1].day.month != day.month:
            price += 1 if day.year in rises.get(day.month, {2014, 2016, 2018}) else -1
        close = Decimal(price)
        bars.append(Bar(day, close, close, close, close, 1000))
    wants = [bool(want) for want in card_rows.one(name).asked([bars], tuple(days))[:, 0]]
    turns = [n for n in range(1, len(days)) if wants[n] != wants[n - 1]]
    return [str(days[n]) for n in turns]


def test_a_fund_is_bought_after_a_month_that_seldom_rose_and_sold_after_one_that_did() -> None:
    """The page's March and September, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (fund,), "next_open")
        rule = row.rule
        assert rule and rule.params["entry"] == {"years": 4, "pct": 25, "wait": 1030}
        assert rule.params["exit"] == {"years": 4, "pct": 75, "wait": 1030}
        seldom, often = {2015}, {2014, 2016, 2017}
        assert _held(name, {3: seldom, 9: often}) == ["2018-04-02", "2018-10-01"]
        assert _held(name, {3: {2015, 2018}, 9: often - {2018}}) == ["2018-04-02", "2018-10-01"]
        assert _held(name, {3: seldom}) == ["2018-04-02"]
        assert _held(name, {3: {2015, 2016}, 9: often}) == []
        assert _held(name, {3: seldom, 9: {2014, 2016}}) == ["2018-04-02"]
        assert _held(name, {3: seldom, 9: often}, date(2014, 3, 3)) == []


def test_the_first_order_is_on_session_1031_and_a_setting_that_means_nothing_is_refused() -> None:
    """February's last close is known from either start; only the wait tells the two apart."""
    assert MONTH_HABIT_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined the list"
    assert _held("g2206-USO", {3: {2015}}, date(2014, 2, 27)) == ["2018-04-02"]
    assert _held("g2206-USO", {3: {2015}}, date(2014, 2, 28)) == []
    for years, pct, wait, why in ((4, 26, 1030, "whole number"), (4, 25, 1029, "need 1030")):
        with pytest.raises(ValueError, match=why):
            MonthHabit(years, pct, wait)
