"""Known answers for the calendar windows a card may name: the dates its own test names."""

from datetime import date
from typing import Any

import pytest

from desk import venues
from lab.card_dates import Window

GOLD_AT_CHRISTMAS = {"anchor": "12-25", "from": -3, "to": 5}  #: g2715
LAST_THREE = {"anchor": "month_end", "from": -4, "to": -1}  #: g2704
BEFORE_HOLIDAYS = {"anchor": "us_holidays", "from": -5, "to": -1}  #: g2318


def _trades(window: dict[str, Any], first: date, last: date) -> list[tuple[date, date]]:
    """Each trade as the close bought at and the close sold at, over New York's sessions."""
    days = venues.sessions("US", first, last)
    held = Window.parse(window).held(days)
    assert not held[-1]
    trades, bought = [], None
    for day, now in zip(days, held, strict=True):
        if now and bought is None:
            bought = day
        elif bought is not None and not now:
            trades.append((bought, day))
            bought = None
    return trades


@pytest.mark.parametrize(
    ("window", "first", "last", "trades"),
    [
        (GOLD_AT_CHRISTMAS, (2026, 12, 1), (2027, 1, 29), [((2026, 12, 22), (2027, 1, 4))]),
        (GOLD_AT_CHRISTMAS, (2023, 12, 1), (2024, 1, 31), [((2023, 12, 20), (2024, 1, 2))]),
        (LAST_THREE, (2026, 8, 3), (2026, 8, 31), [((2026, 8, 26), (2026, 8, 31))]),
        (LAST_THREE, (2026, 5, 1), (2026, 5, 29), [((2026, 5, 26), (2026, 5, 29))]),
        (BEFORE_HOLIDAYS, (2026, 11, 2), (2026, 11, 30), [((2026, 11, 19), (2026, 11, 25))]),
        (BEFORE_HOLIDAYS, (2026, 12, 1), (2026, 12, 31), [((2026, 12, 18), (2026, 12, 31))]),
        (BEFORE_HOLIDAYS, (2026, 3, 9), (2026, 4, 30), []),
        (BEFORE_HOLIDAYS, (2021, 12, 27), (2022, 1, 7), []),
    ],
    ids=[
        "g2715-christmas-on-a-friday",
        "g2715-christmas-on-a-monday",
        "g2704-a-month-of-21-sessions",
        "g2704-a-month-ending-on-a-sunday",
        "g2318-thanksgiving",
        "g2318-christmas-joined-to-new-year",
        "g2318-good-friday-is-not-named",
        "g2318-a-new-year-the-exchange-does-not-close-for",
    ],
)
def test_a_window_trades_on_the_days_its_card_names(
    window: dict[str, Any], first: Any, last: Any, trades: Any
) -> None:
    """In at one close, out at another, on the exchange's sessions; two that touch are one trade."""
    wanted = [(date(*bought), date(*sold)) for bought, sold in trades]
    assert _trades(window, date(*first), date(*last)) == wanted


def test_days_that_start_inside_a_window_wait_for_the_next_one() -> None:
    """A window whose buying close came before the first day held is not joined late."""
    assert _trades(GOLD_AT_CHRISTMAS, date(2026, 12, 23), date(2027, 1, 29)) == []


@pytest.mark.parametrize("anchor", ["month_end", "us_holidays", "12-25"])
@pytest.mark.parametrize(("bought", "sold"), [(1, 3), (2, 5), (-2, 2), (-4, -1)])
def test_a_window_is_the_same_wherever_the_days_start(anchor: str, bought: int, sold: int) -> None:
    """Days cut from the front lose the windows already begun and move no other."""
    days = venues.sessions("US", date(2025, 11, 3), date(2026, 3, 20))
    window = {"anchor": anchor, "from": bought, "to": sold}
    whole = _trades(window, days[0], days[-1])
    for first in days[1:-8]:
        assert _trades(window, first, days[-1]) == [t for t in whole if t[0] >= first]


def test_a_window_after_an_old_year_anchor_opens_in_the_new_year() -> None:
    """Days that begin in January still meet a window counted from the December before."""
    late = {"anchor": "12-25", "from": 5, "to": 7}
    wanted = [(date(2027, 1, 4), date(2027, 1, 6))]
    assert _trades(late, date(2027, 1, 4), date(2027, 1, 29)) == wanted


def test_later_days_change_no_earlier_answer() -> None:
    """What is held after a close is the same with and without the days that follow it."""
    days = venues.sessions("US", date(2025, 11, 3), date(2026, 2, 27))
    for window in map(Window.parse, (GOLD_AT_CHRISTMAS, LAST_THREE, BEFORE_HOLIDAYS)):
        whole = window.held(days).tolist()
        for cut in range(1, len(days)):
            assert window.held(days[:cut]).tolist() == whole[:cut]


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"anchor": "full moon"}, "full moon"),
        ({"anchor": "13-01"}, "13-01"),
        ({"anchor": "02-29"}, "02-29"),
        ({"anchor": "W52-5"}, "W52-5"),
        ({"from": 0}, "window from"),
        ({"to": "5"}, "window to"),
        ({"to": 251}, "window to"),
        ({"from": 5}, "before"),
        ({"days": 3}, "days"),
    ],
)
def test_a_window_of_unknown_parts_is_refused_by_name(change: dict[str, Any], why: str) -> None:
    """A part the list does not hold is refused, saying which."""
    with pytest.raises(ValueError, match=why):
        Window.parse({**GOLD_AT_CHRISTMAS, **change})


@pytest.mark.parametrize(
    ("window", "first", "last", "trades"),
    [
        (LAST_THREE, (2012, 10, 1), (2012, 10, 31), [((2012, 10, 26), (2012, 10, 31))]),
        (
            {"anchor": "10-29", "from": -2, "to": 1},
            (2012, 10, 1),
            (2012, 11, 9),
            [((2012, 10, 25), (2012, 10, 31))],
        ),
        (GOLD_AT_CHRISTMAS, (2006, 12, 1), (2007, 1, 31), [((2006, 12, 20), (2007, 1, 3))]),
    ],
    ids=["storm-inside", "storm-on-the-selling-day", "mourning-on-the-selling-day"],
)
def test_a_closing_nobody_foresaw_never_moves_a_buy_made_before_it(
    window: dict[str, Any], first: Any, last: Any, trades: Any
) -> None:
    """Sessions are counted on the calendar as it was planned: Sandy shut 29 and 30 October 2012,
    known on the 28th, so the month's last three were bought on the 26th; a sale due on a day that
    turned out shut is made at the next close there was."""
    wanted = [(date(*bought), date(*sold)) for bought, sold in trades]
    assert _trades(window, date(*first), date(*last)) == wanted


def test_a_day_new_york_is_shut_is_refused_by_its_date() -> None:
    """A bar on a holiday belongs to another exchange, and is never read as a day out."""
    days = venues.sessions("US", date(2026, 12, 1), date(2027, 1, 29))
    with pytest.raises(ValueError, match="2026-12-25"):
        Window.parse(GOLD_AT_CHRISTMAS).held(tuple(sorted({*days, date(2026, 12, 25)})))


@pytest.mark.parametrize("gone", [date(2026, 12, 22), date(2027, 1, 4)])
def test_a_missing_trading_day_is_refused_never_moved(gone: date) -> None:
    """The close a window buys or sells at, lost from inside the days, stops it by its date."""
    days = venues.sessions("US", date(2026, 12, 1), date(2027, 1, 29))
    with pytest.raises(ValueError, match=str(gone)):
        Window.parse(GOLD_AT_CHRISTMAS).held(tuple(d for d in days if d != gone))
