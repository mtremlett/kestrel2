"""simcity: a rehearsed day is judged by the desk's own limit on the new lines entered in a day."""

from __future__ import annotations

import sys
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_simcity import RATES, ROOM, SHORT

from desk import book, book_parts2, day_parts, halt, orders, simcity, simcity_world
from desk.simcity_census import Census

sys.path.insert(0, str(Path(__file__).parents[1] / "scenes"))  #: the scenes' rehearsal data
from rehearsal import LINES, SESSIONS  # noqa: E402  the path above comes first


def _record(on: date) -> day_parts.Record:
    """The day's record, its book the broker's: what is judged here is the ledger alone."""
    none = Decimal(0)
    return day_parts.Record(on, none, orders.Charges(*(none,) * 5), none, (), none, 2)


def _judged(
    root: Path, patch: pytest.MonkeyPatch, limit: int, before: int = 0, rule: str = "rsi2_pullback"
) -> list[bool]:
    """What a day that bought two lines, the first `before` of them held already from the day
    before, is told of the day's limit on new lines."""
    root.mkdir()
    patch.setattr(simcity_world, "FAULTY", 10**9)
    room = replace(ROOM, new_lines=limit)
    life = simcity._Life(root, SHORT, room, RATES, 0, Census(simcity.PATH))
    for day, lines in ((SESSIONS[1], LINES[:before]), (SESSIONS[2], LINES[:2])):
        life.pretend.open(day)
        for line in lines:
            name = f"{day:%Y%m%d}-{rule}-{line.symbol}"
            buy = orders.Order(name, line, 4, Decimal(50), Decimal(1), Decimal(1))
            book_parts2.rest(root, buy)
            life.pretend.place(buy)
        book.collect(root, life.pretend)
    bought = {f.symbol for f in book.fills(root) if f.day == SESSIONS[2] and f.quantity > 0}
    assert bought == {line.symbol for line in LINES[:2]}, "the planted buys did not fill"
    patch.setattr(life, "attempt", _record)
    patch.setattr(halt, "morning", lambda *_: {halt.Blocker.BOOK: ()})
    life.live(SESSIONS[2])
    return [kept for words, kept in life.kept.items() if "new lines" in words]


def test_a_rehearsed_day_with_more_new_lines_than_the_limit_breaks_a_promise(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two lines bought in one day break a limit of one and keep a limit of two; shares added to
    a line held since the day before, the zoo's buys and a stranger's shares are no new line."""
    over = _judged(tmp_path / "over", monkeypatch, 1)
    assert over == [False], f"a day past its limit on new lines was not named: {over}"
    assert _judged(tmp_path / "within", monkeypatch, 2) == [True]
    assert _judged(tmp_path / "added", monkeypatch, 1, before=1) == [True]
    assert _judged(tmp_path / "zoo", monkeypatch, 1, rule="zoo_down") == [True]
    assert _judged(tmp_path / "stranger", monkeypatch, 1, rule="stranger") == [True]
