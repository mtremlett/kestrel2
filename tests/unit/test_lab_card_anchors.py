"""Known answers for the dated days a card's window may sit at: the lists whole and in order, the
days counted from them as each card counts, and no day answered for near a list's end."""

from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from desk import venues
from lab import card_anchors, card_dates
from lab.card_dates import Window

EVEN = {"anchor": "even_fed_days", "from": -1, "to": 1}  #: g3053
NEW = {"anchor": "new_moon_days", "from": -1, "to": 1}  #: g3473b
GOLD = {"anchor": "gold_holidays", "from": -2, "to": 3}  #: g2346
PAYDAY = {"anchor": "after_the_15th", "from": -1, "to": 1}  #: g2706
LATE = {"anchor": "month_end", "from": 15, "to_next": -1, "counts": "held"}  #: g2390


def _turns(window: dict[str, Any], first: date, last: date) -> list[date]:
    """The closes traded at, in and out by turns, over New York's sessions."""
    days = venues.sessions("US", first, last)
    turns = np.diff(Window.parse(window).held(days).astype(int), prepend=0)
    return [days[at] for at in np.flatnonzero(turns)]


def _made(monkeypatch: pytest.MonkeyPatch, *dates: date) -> None:
    """These dates in every list's place."""
    monkeypatch.setattr(card_anchors, "listed", lambda _: dates)


def test_each_list_is_whole_and_names_its_source() -> None:
    """Every year has all of its dates, none on a day it cannot be, none left out between two."""
    assert {path.stem for path in card_anchors.DATE_LISTS.glob("*.toml")} == {
        name for name, _ in card_anchors.DATED.values() if name
    }
    for path in card_anchors.DATE_LISTS.glob("*.toml"):
        assert "source = " in path.read_text("utf-8") and "known = " in path.read_text("utf-8")
    fed, gold, moons = map(card_anchors.listed, ("fed_meetings", "gold_holidays", "full_moons"))
    assert all(sum(day.year == year for day in fed) == 8 for year in range(1994, 2027))
    assert (fed[0], fed[-1]) == (date(1993, 12, 21), date(2027, 1, 27))
    assert not [
        day for day in fed if day.weekday() > 4 or day not in card_anchors.planned(day.year)
    ]
    assert all(sum(day.year == year for day in gold) == 4 for year in range(2005, 2027))
    assert sum((day.month, day.day) == (12, 25) for day in gold) == len(gold) / 4
    apart = {b - a for a, b in zip(moons, moons[1:], strict=False)}
    assert apart == {timedelta(29), timedelta(30)}
    month = (moons[-1] - moons[0]) / (len(moons) - 1)
    assert abs(month - timedelta(days=29.530588)) < timedelta(hours=2)


@pytest.mark.parametrize(
    "days", ['2020 = ["03-02", "02-01"]', '2020 = ["02-01"]\n2022 = ["02-01"]', '2020 = ["02-30"]']
)
def test_a_list_out_of_order_or_with_a_hole_is_refused(
    days: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A date in the wrong place, a year left out, a day that is none."""
    (tmp_path / "made_up.toml").write_text(f"[days]\n{days}\n", "utf-8")
    monkeypatch.setattr(card_anchors, "DATE_LISTS", tmp_path)
    with pytest.raises(ValueError, match="made_up: a date out of its order|day is out of range"):
        card_anchors.listed("made_up")


def test_the_even_weeks_are_as_many_as_the_card_was_counted_to_have() -> None:
    """Counted beforehand on the calendar alone: 3,851 even sessions of 1994 to 22 December 2026 in
    819 whole trades; 2,941 new-moon sessions in 293; gold 330 in 82."""
    for window, first, last, held, trades in (
        (EVEN, date(1993, 12, 31), date(2026, 12, 22), 3851, 819),
        (NEW, date(2003, 4, 14), date(2026, 12, 22), 2941, 293),
        (GOLD, date(2005, 1, 3), date(2025, 12, 31), 330, 82),
    ):
        days = venues.sessions("US", first, last)
        got = Window.parse(window).held(days)
        assert (int(got.sum()), len(_turns(window, first, last)) // 2) == (held, trades)


def test_a_long_gap_between_meetings_has_a_fourth_even_week(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """g3053's second case: meetings of 7 January and 4 March 2026, 40 weekdays apart, so days 29 to
    33 all come before day -6; bought before the holiday, on Friday the 13th."""
    _made(monkeypatch, date(2026, 1, 7), date(2026, 3, 4), date(2026, 4, 29))
    traded = _turns(EVEN, date(2026, 2, 9), date(2026, 3, 3))
    assert traded == [date(2026, 2, 13), date(2026, 2, 23), date(2026, 3, 2)]
    _made(monkeypatch, date(2026, 1, 7), date(2026, 3, 18), date(2026, 4, 29))
    traded = _turns(EVEN, date(2026, 2, 9), date(2026, 3, 18))  #: 50 apart: days 39 to 43 are odd
    assert traded == [date(2026, 2, 13), date(2026, 2, 23), date(2026, 3, 16)]


def test_days_that_begin_inside_a_run_do_not_join_it_late() -> None:
    """A run of listed days is one trade, bought at one close or not at all."""
    days = venues.sessions("US", date(2026, 3, 2), date(2026, 8, 3))
    for window in (NEW, EVEN, GOLD, PAYDAY, LATE):
        whole = _turns(window, days[0], days[-1])
        pairs = list(zip(whole[::2], whole[1::2], strict=False))
        assert len(pairs) > (window is not GOLD) * 3
        for first in days[1 : days.index(pairs[-1][0]) + 1]:
            left = [day for pair in pairs if pair[0] >= first for day in pair]
            assert _turns(window, first, pairs[-1][1]) == left


def test_later_days_change_no_earlier_answer() -> None:
    """What is held after a close is the same with every later day cut off."""
    days = venues.sessions("US", date(2025, 9, 2), date(2026, 5, 29))
    for window in map(Window.parse, (EVEN, NEW, GOLD, PAYDAY, LATE)):
        whole = window.held(days).tolist()
        assert any(whole)
        for cut in range(1, len(days)):
            assert window.held(days[:cut]).tolist() == whole[:cut]


@pytest.mark.parametrize(
    ("window", "ends"), [(EVEN, "2027-01-20"), (NEW, "2027-12-06"), (GOLD, "2026-12-18")]
)
def test_no_day_is_answered_for_near_a_lists_end_or_after_it(
    window: dict[str, Any], ends: str
) -> None:
    """Out of the market for want of a date would be a sale nobody decided."""
    end, held = date.fromisoformat(ends), Window.parse(window).held
    assert len(held(venues.sessions("US", end - timedelta(20), end)))
    with pytest.raises(ValueError, match=f"its dates end on {end}"):
        held(venues.sessions("US", end - timedelta(20), end + timedelta(4)))


@pytest.mark.parametrize(
    ("window", "starts"), [(EVEN, "1993-12-21"), (NEW, "2003-01-21"), (GOLD, "2005-01-03")]
)
def test_no_day_is_answered_for_before_a_list_begins(window: dict[str, Any], starts: str) -> None:
    """A day before its first date is not a day out of the market: nobody has said."""
    first, asked = date.fromisoformat(starts), Window.parse(window)
    days = venues.sessions("US", first - timedelta(9), first + timedelta(60))
    assert any(asked.held(tuple(d for d in days if d >= first)))
    with pytest.raises(ValueError, match="its dates begin on"):
        asked.held(tuple(d for d in days if d >= max(e for e in days if e < first)))


@pytest.mark.parametrize(
    ("shut", "traded"),
    [
        (date(2026, 6, 5), [date(2026, 6, 8), date(2026, 6, 18)]),
        (date(2026, 6, 18), [date(2026, 6, 5), date(2026, 6, 22)]),
    ],
    ids=["g3473b-case-E-the-day-it-buys", "g3473b-case-G-the-day-it-sells"],
)
def test_a_day_shut_without_warning_is_traded_at_the_next_close_there_is(
    shut: date, traded: list[date], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The card's two made-up closures."""
    held = venues.sessions
    monkeypatch.setattr(venues, "sessions", lambda *ask: tuple(d for d in held(*ask) if d != shut))
    card_dates._sat.cache_clear()
    assert _turns(NEW, date(2026, 5, 26), date(2026, 7, 2)) == traded
    card_dates._sat.cache_clear()


def test_a_window_to_the_next_anchor_holds_nothing_in_a_month_too_short_for_it() -> None:
    """From the 20th session to the month's last: 21 sessions in April 2025, 19 in February 2023; a
    window that ends at or after the next anchor is refused."""
    twentieth = {"anchor": "month_end", "from": 20, "to_next": -1}
    assert _turns(twentieth, date(2023, 2, 1), date(2023, 2, 28)) == []
    april = _turns(twentieth, date(2025, 4, 1), date(2025, 4, 30))
    assert april == [date(2025, 4, 29), date(2025, 4, 30)]
    for wrong in ({"to_next": 1}, {"to_next": 0}, {"to": 5}):
        with pytest.raises(ValueError, match="window"):
            Window.parse(twentieth | wrong)


BEFORE = (date(2024, 1, 31), date(2024, 6, 14))
AFTER = (*BEFORE, date(2024, 6, 21))


def test_a_listed_day_added_later_never_moves_an_answer_already_given(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A window bought ten sessions before each listed day: every day it answers for with the list
    as it stood is answered the same once a later day joins the list, or is refused."""
    window = Window.parse({"anchor": "gold_holidays", "from": -10, "to": -8})
    days = venues.sessions("US", date(2024, 1, 2), date(2024, 12, 31))
    answers = []
    for listed in (BEFORE, AFTER):
        monkeypatch.setattr(card_anchors, "listed", lambda _, made=listed: made)
        given = []
        for day in days:
            try:
                given.append(bool(window.held(tuple(d for d in days if d <= day))[-1]))
            except ValueError:
                break
        answers.append(given)
    old, new = answers
    assert len(old) == len([d for d in days if d <= date(2024, 6, 5)])
    _made(monkeypatch, *BEFORE)
    assert card_anchors.last_known("gold_holidays", -10) == date(2024, 6, 5)
    _made(monkeypatch, date(2023, 12, 1), date(2024, 1, 3))  # a list ending just after a new year
    assert card_anchors.last_known("gold_holidays", -10) == date(2023, 12, 25)
    with pytest.raises(ValueError, match="not counted"):
        card_anchors.last_known("gold_holidays", -800)
    assert old == new[: len(old)]
