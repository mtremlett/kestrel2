"""A record with no profit figure for the tickets' side holds its buys over the week's turn."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
from test_tickets import ANSWER, DAYS, GOLD, UK, US, Home, _bar, _next, _ready, _record

from desk import book, strategy
from desk.halt import Blocker

THURSDAY, FRIDAY = DAYS[3], DAYS[4]
MONDAY, TUESDAY = FRIDAY + timedelta(3), FRIDAY + timedelta(4)


def _over_the_weekend(data: Path) -> Home:
    """Gold held since Tuesday, and a ticket made at Friday's close that wants ISF alone."""
    data.mkdir()
    days = [*DAYS, MONDAY, TUESDAY]
    home = _ready(Home(data, prices={x: [_bar(d) for d in days] for x in (GOLD, UK, US)}))
    assert [s.filled for s in home.round(DAYS[1])] == [1]
    home.hand(FRIDAY, (ANSWER, "passed", ["ISF"]))
    return home


def _monday(data: Path, *kept: tuple[date, str | None, str | None]) -> tuple[Home, book.Sent]:
    """Monday's answer to the ticket after these records; gold, not wanted, is always sold."""
    home = _over_the_weekend(data)
    for on, profit, inc in kept:
        _record(home, on, profit, inc)
    sold, bought = _next(home, MONDAY)
    assert (sold.order_id.split("-")[-1], sold.filled) == ("SGLN", 1), "a sale is never held"
    return home, bought


def test_a_blank_friday_holds_mondays_ticket_and_a_good_monday_lets_tuesdays_go(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(strategy, "STRATEGIES", {})  #: the desk's own rules decide nothing here
    assert FRIDAY.isocalendar()[:2] != MONDAY.isocalendar()[:2]
    for name, kept in {
        "quiet days alone": (),
        "a good Friday": ((FRIDAY, "5", "0"),),
        "the tickets' side alone has its figure": ((FRIDAY, None, "0"),),
        "a blank Thursday settled by Friday": ((THURSDAY, None, None), (FRIDAY, "5", "0")),
    }.items():
        _, bought = _monday(tmp_path / name, *kept)
        assert (bought.filled, bought.blocker) == (1, None), f"{name}: {bought.reason}"
    home, held = _monday(tmp_path / "a blank Friday", (FRIDAY, None, None))
    assert (held.filled, held.blocker) == (0, Blocker.GATE), "Monday's ticket was bought"
    assert f"the record of {FRIDAY} has no profit" in str(held.reason)
    assert book.positions(home.root) == {}
    _record(home, MONDAY, "5", "0")
    home.hand(MONDAY, (ANSWER, "passed", ["ISF"]))
    (bought,) = _next(home, TUESDAY)
    assert (bought.filled, bought.blocker) == (1, None), "a later good record settles it"
    assert book.positions(home.root) == {"ISF": 1}
