"""The night's log names its stages, how far it has got and where its time went."""

import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import venues
from desk.lines import Line
from desk.store import Bar
from lab import night_final, universe, universe_broker


def _bars(line: Line, day: date) -> tuple[Bar, ...]:
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + n % 3) for n in range(len(days))]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_the_nights_log_names_each_stage_how_far_it_is_and_where_the_time_went(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Three lines, six minutes each at the archive: no ten minutes pass without a count."""
    lines = universe.SP500[:3]
    now = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    printed: list[str] = []
    before_third: list[str] = []

    def archive(line: Line, day: date) -> tuple[Bar, ...]:
        if line in lines:
            printed.append(capsys.readouterr().out)
            if line == lines[2]:
                before_third.append("".join(printed))
            now[0] += 360.0
            if line == lines[1]:  # a refused ask took its six minutes too
                raise OSError("slow, then refused")
        return _bars(line, day)

    write = universe_broker.write

    def slow_write(path: Path, line: Line, *rest: Any) -> None:
        now[0] += 60.0 if line == lines[2] else 0.0  # a minute that is not the archive's
        write(path, line, *rest)

    monkeypatch.setattr(universe_broker, "write", slow_write)
    universe.nightly(tmp_path, date(2026, 11, 13), lines, archive)
    out = "".join(printed) + capsys.readouterr().out
    assert "night: refresh begins\n" in before_third[0]
    assert "night: refresh: 1 of 3 lines done\n" in before_third[0]
    assert "night: refresh: 2 of 3 lines done\n" in before_third[0]
    assert "night: refresh asked the archive for 18 min\n" in out
    assert "night: refresh took 1140 s\n" in out


@pytest.mark.parametrize(
    ("refused", "words"),
    [(False, "lines were final"), (True, "pass ended, 1 of them not final,")],
)
def test_the_nights_log_says_how_many_minutes_after_its_start_the_tickets_lines_were_final(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    refused: bool,
    words: str,
) -> None:
    """The tickets' line takes 42 minutes at the archive, the other line ten hours."""
    ticket = universe_broker.tickets(universe.UNIVERSE)[0]
    other = next(x for x in universe.SP500 if not universe_broker.tickets([x]))
    monkeypatch.setattr(night_final, "TICKET_LINES", {(ticket.symbol, ticket.venue): ticket})
    now = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    before_other: list[str] = []

    def archive(line: Line, day: date) -> tuple[Bar, ...]:
        if line == ticket:
            now[0] += 42 * 60.0
            if refused:
                raise OSError("refused: the line stays not final")
        if line == other:
            before_other.append(capsys.readouterr().out)
            now[0] += 36000.0
        return _bars(line, day)

    universe.nightly(tmp_path, date(2026, 11, 13), (other, ticket), archive)
    assert f"night: the tickets' {words} 42 min after the start\n" in before_other[0]
