"""The tickets' lines are final only with their copies with dividends in."""

import re
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import venues
from desk.lines import TAG, Line
from desk.store import Bar
from lab import universe, universe_broker

DAY = date(2026, 11, 13)


def _bars(line: Line, day: date) -> tuple[Bar, ...]:
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + n % 3) for n in range(len(days))]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_the_tickets_copies_with_dividends_are_refreshed_before_they_are_called_final(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The ticket fund is last in the night's list, its copy last among the copies."""
    copies = {ln.symbol: ln for ln in universe.FUNDS_ADJUSTED}
    mine = next(
        ln for ln in universe_broker.tickets(universe.UNIVERSE) if ln.symbol + TAG in copies
    )
    others = [ln for ln in universe.UNIVERSE if not universe_broker.tickets([ln])]
    other = next(ln for ln in others if ln.symbol + TAG in copies)
    twins = (copies[other.symbol + TAG], copies[mine.symbol + TAG])
    monkeypatch.setattr(universe, "FUNDS_ADJUSTED", twins)
    monkeypatch.setattr(universe, "SHARES_ADJUSTED", ())
    monkeypatch.setattr(universe, "LONDON_ADJUSTED", ())
    monkeypatch.setattr(universe, "REFERENCE_SERIES", universe.REFERENCE_SERIES[:1])
    log: list[str] = []
    asked: list[tuple[str, bool]] = []
    refuse: set[str] = set()

    def note(name: str) -> None:
        log.append(capsys.readouterr().out)
        asked.append((name, "tickets' lines final" in "".join(log)))

    def ask(line: Line, day: date) -> tuple[Bar, ...]:
        note(line.symbol)
        return _bars(line, day)

    def whole(line: Line, day: date, **_: date) -> tuple[Bar, ...]:
        note(line.symbol)
        if line.symbol in refuse:
            raise ValueError("no answer")
        return _bars(line, day)

    universe.nightly(tmp_path / "a", DAY, (other, mine), ask, whole=whole)
    names = [name for name, _ in asked]
    copy = mine.symbol + TAG
    assert names.index(copy) < names.index(other.symbol), "the ticket's copy comes first"
    assert (copy, False) in asked, "it is asked before the lines are called final"
    assert names.count(copy) == 1 and names.count(other.symbol + TAG) == 1

    capsys.readouterr()
    refuse.add(copy)
    universe.nightly(tmp_path / "b", DAY, (other, mine), ask, whole=whole)
    log.append(capsys.readouterr().out)
    said = re.findall(r"tickets' lines final:.*", "".join(log))[-1]
    assert "not final:" in said and mine.symbol in said.split("not final:")[1]
