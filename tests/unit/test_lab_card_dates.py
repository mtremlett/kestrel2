"""Known answers for the calendar windows a card may name: the dates its own test names."""

import tomllib
from datetime import date
from typing import Any

import pytest

from desk import venues
from lab.card_dates import Window
from lab.card_rows import Row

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


#: a row's own dates, planted: each with the day it was published
PLANTED = [
    {"day": date(2024, 3, 12), "known": date(2024, 1, 2)},
    {"day": date(2024, 7, 23), "known": date(2024, 6, 3)},
    {"day": date(2024, 11, 5), "known": date(2024, 9, 3)},
]
OWN = {"dates": PLANTED, "source": "a planted calendar", "from": -2, "to": 2}


def test_a_rows_own_dates_are_held_in_their_windows_and_nowhere_else() -> None:
    """Three planted dates, three trades, each counted from its date on the planned sessions."""
    assert _trades(OWN, date(2024, 1, 2), date(2024, 10, 25)) == [
        (date(2024, 3, 8), date(2024, 3, 13)),
        (date(2024, 7, 19), date(2024, 7, 24)),
    ]
    later = {**OWN, "dates": [*PLANTED, {"day": date(2025, 3, 11), "known": date(2025, 1, 2)}]}
    assert _trades(later, date(2024, 10, 1), date(2024, 12, 31)) == [
        (date(2024, 11, 1), date(2024, 11, 6))
    ]


@pytest.mark.parametrize(
    ("bought", "known", "refused"),
    [
        (-2, date(2024, 7, 18), False),  #: the eve of the close it is bought at
        (-2, date(2024, 7, 19), True),  #: the day of that close
        (-2, date(2024, 7, 24), True),  #: after its day
        (1, date(2024, 7, 22), False),
        (1, date(2024, 7, 23), True),  #: its own day
        (1, date(2024, 8, 1), True),
    ],
)
def test_a_date_published_too_late_to_be_used_is_refused(
    bought: int, known: date, refused: bool
) -> None:
    """Nothing is bought, on or before its date, on a date nobody had yet published."""
    window = {**OWN, "dates": [{"day": date(2024, 7, 23), "known": known}], "from": bought}
    if not refused:
        Window.parse(window)
        return
    with pytest.raises(ValueError, match="2024-07-23 was not known"):
        Window.parse(window)


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"dates": []}, "no dates"),
        ({"dates": PLANTED[::-1]}, "order"),
        ({"dates": [PLANTED[0], PLANTED[0]]}, "order"),
        ({"dates": [{"day": date(2024, 7, 23)}]}, "day and known"),
        ({"dates": [{"day": "2024-07-23", "known": date(2024, 1, 2)}]}, "day and known"),
        ({"source": " "}, "source"),
        ({"anchor": "12-25"}, "anchor"),
        ({"to_next": -1}, "to"),
    ],
)
def test_a_rows_own_dates_of_unknown_parts_are_refused(change: dict[str, Any], why: str) -> None:
    """A list with no source, out of order or half written is refused, saying which."""
    with pytest.raises(ValueError, match=why):
        Window.parse({**OWN, **change})


def test_a_rows_own_dates_answer_for_no_day_outside_them() -> None:
    """From the first date's year, and, as a list on file, to a week before its last date."""
    window = Window.parse(OWN)
    assert window.known == date(2024, 1, 1)
    with pytest.raises(ValueError, match="begin on 2024-01-01"):
        window.held(venues.sessions("US", date(2023, 12, 1), date(2024, 2, 1)))
    with pytest.raises(ValueError, match="end on"):
        window.held(venues.sessions("US", date(2024, 10, 1), date(2024, 11, 5)))


def test_a_rows_own_dates_stand_in_its_file_and_answer_its_cases() -> None:
    """A row written as a file, its dates TOML's own, read as any other row."""
    text = """
    card = "planted"
    card_sha256 = "0"
    lines = ["SPY"]
    fill = "same_close"
    cases = [{from = "2024-03-01", to = "2024-03-28", trades = ["2024-03-08", "2024-03-13"]}]
    [when.window]
    source = "a planted calendar"
    from = -2
    to = 2
    dates = [{day = 2024-03-12, known = 2024-01-02}, {day = 2024-07-23, known = 2024-06-03}]
    """
    row = Row.parse("planted", tomllib.loads(text))
    assert isinstance(row.when, Window) and row.when.known == date(2024, 1, 1)
