"""The nightly refresh asks the broker first; the free archive fills only what it lacks."""

import sqlite3
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, fallbacks, history, venues
from desk.lines import Line
from desk.store import Answer, Bar, Refused
from lab import night_final, universe, universe_broker

DAY = date(2026, 11, 13)
HELD, UNHEARD = universe.SP500[:2]


def _bars(line: Line, day: date, close: int) -> tuple[Bar, ...]:
    """Sessions before the day, no two running at one price."""
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(close + n % 3) for n in range(len(days))]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_the_nightly_asks_the_broker_first_and_the_archive_fills_only_what_it_lacks(
    tmp_path: Path,
) -> None:
    """The broker's days are kept as the broker's; a line it refuses is the archive's."""
    asked: list[int] = []

    def broker(lines: Sequence[Line], day: date) -> dict[Line, Answer]:
        asked.append(len(lines))
        return {ln: _bars(ln, day, 100)[1:] if ln == HELD else Refused("not heard") for ln in lines}

    lines = universe.SP500[: history.MOST + 1]
    said = universe.nightly(tmp_path, DAY, lines, lambda ln, d: _bars(ln, d, 101), broker=broker)
    assert sum(asked) == len(lines)
    assert max(asked) <= history.MOST
    assert f"{len(lines) - 1} lines the broker did not answer" in said
    found = sqlite3.connect(bars.files(tmp_path / bars.LIVE)[bars.DAILY])
    query = "SELECT source, count(*) FROM bar WHERE symbol = ? GROUP BY source"
    count = len(_bars(HELD, DAY, 1))
    ibkr, free = bars.Source.IBKR.value, bars.Source.ARCHIVE.value
    assert dict(found.execute(query, (HELD.symbol,))) == {ibkr: count - 1, free: 1}
    assert dict(found.execute(query, (UNHEARD.symbol,))) == {free: count}
    found.close()


def _sources(home: Path, line: Line) -> dict[date, bars.Source]:
    return bars.by_day(home / bars.LIVE, line)


def test_a_gateway_back_after_the_archive_pass_is_asked_again_and_the_share_said(
    tmp_path: Path,
) -> None:
    calls: list[int] = []

    def broker(lines: Sequence[Line], day: date) -> dict[Line, Answer]:
        calls.append(len(lines))
        if len(calls) == 1:
            return {ln: Refused(f"{history.GATEWAY_AWAY}: restarting") for ln in lines}
        return {ln: _bars(ln, day, 100) if ln == HELD else Refused("no") for ln in lines}

    fetched: list[str] = []

    def free(line: Line, day: date) -> tuple[Bar, ...]:
        fetched.append(line.symbol)
        return _bars(line, day, 101)

    lines = (HELD, UNHEARD)
    said = universe.nightly(tmp_path, DAY, lines, free, broker=broker)
    assert fetched.count(HELD.symbol) == 1, "a late broker answer fetches nothing from the archive"
    assert set(_sources(tmp_path, HELD).values()) == {bars.Source.IBKR}
    assert "1 lines the broker did not answer" in said and "FRESH-DATA RED" in said
    kept = fallbacks.read(tmp_path / bars.LIVE)
    assert UNHEARD.symbol in {row["symbol"] for row in kept}


def test_a_silent_gateway_is_given_up_after_three_conversations_and_on_a_spent_pass() -> None:
    asked: list[int] = []

    def silent(lines: Sequence[Line], _day: date) -> dict[Line, Answer]:
        asked.append(len(lines))
        return {ln: Refused(f"{history.HISTORY_SILENCE} 45 s of asking") for ln in lines}

    lines = universe.SP500[: history.MOST * 10]
    top = universe_broker.asked(DAY, lines, silent)
    assert len(asked) == universe_broker.SILENT_RUN
    assert len(universe_broker.away(top)) == len(lines), "every line is asked again later"
    ticks = iter((0.0, 0.0, universe_broker.ASK_SECONDS + 1.0, universe_broker.ASK_SECONDS + 2.0))
    heard: list[int] = []

    def slow(batch: Sequence[Line], _day: date) -> dict[Line, Answer]:
        heard.append(len(batch))
        return {ln: Refused("no") for ln in batch}

    universe_broker.asked(DAY, lines[: history.MOST * 3], slow, lambda: next(ticks))
    assert len(heard) == 1


def test_a_broker_bar_the_checks_throw_out_or_a_frozen_run_is_never_stored_as_its_own(
    tmp_path: Path,
) -> None:
    def broker(lines: Sequence[Line], day: date) -> dict[Line, Answer]:
        out: dict[Line, Answer] = {}
        for line in lines:
            good = _bars(line, day, 100)
            last = good[-1]
            broken = Bar(last.day, last.high + 5, last.high, last.low, last.close, 1)
            still = Decimal(100)
            flat = tuple(Bar(b.day, still, still, still, still, 0) for b in good)
            out[line] = (*good[:-1], broken) if line == HELD else flat
        return out

    universe.nightly(tmp_path, DAY, (HELD, UNHEARD), lambda ln, d: _bars(ln, d, 101), broker=broker)
    newest = _bars(HELD, DAY, 1)[-1].day
    assert _sources(tmp_path, HELD)[newest] == bars.Source.ARCHIVE, "the good day is not lost"
    flat = _sources(tmp_path, UNHEARD)
    theirs = [day for day, source in flat.items() if source == bars.Source.IBKR]
    assert theirs == [min(flat)], "only the run's first bar stands as the broker's"


def test_the_retry_asks_only_in_what_the_first_pass_left_and_reaches_the_unheard() -> None:
    top: universe_broker.Top = {HELD: Refused(f"{history.HISTORY_SILENCE} 45 s of asking")}
    asked: list[int] = []

    def broker(lines: Sequence[Line], day: date) -> dict[Line, Answer]:
        asked.append(len(lines))
        return {ln: _bars(ln, day, 100) for ln in lines}

    kept: list[Line] = []
    universe_broker.retried(DAY, top, broker, lambda ln, _: kept.append(ln), 0.0)
    assert not asked and not kept, "no asking time left: nothing is asked"
    universe_broker.retried(DAY, top, broker, lambda ln, _: kept.append(ln), 60.0)
    assert kept == [HELD], "a line never heard is asked again"


def test_the_night_asks_the_tickets_own_lines_first_and_says_they_are_final(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A desk line listed last is asked, kept and said final before any other line is asked;
    one with no bar for the last session, or parked for an earlier one, is said not to be."""
    listed = {line.symbol: line for line in universe.SP500}
    other, mine = universe.SP500[0], listed["AAPL"]
    monkeypatch.setattr(night_final, "TICKET_LINES", {("AAPL", "US"): mine})  # no other
    printed: list[str] = []
    before_other: list[tuple[str, bool]] = []
    answers = {line: _bars(line, DAY, 100) for line in (other, mine)}

    def seen(line: Line) -> None:
        printed.append(capsys.readouterr().out)
        if line == other:
            try:
                held = bool(_sources(tmp_path, mine))
            except FileNotFoundError:
                held = False
            before_other.append(("".join(printed), held))

    def broker(lines: Sequence[Line], _day: date) -> dict[Line, Answer]:
        for line in lines:
            seen(line)
        return {line: answers[line] for line in lines}

    def archive(line: Line, _day: date) -> tuple[Bar, ...]:
        seen(line)
        return answers.get(line, _bars(line, DAY, 100))

    universe.nightly(tmp_path, DAY, (other, mine), archive, broker=broker)
    said, kept = before_other[0]
    assert kept, "the desk's own line is kept before any other line is asked"
    assert "tickets' lines final: 1 of 2 lines of the night\n" in said
    unfinished = "tickets' lines final: 0 of 2 lines of the night; not final: AAPL"
    whole = answers[mine]
    for lost, cut in (("last", whole[:-1]), ("earlier", whole[:-4] + whole[-3:])):
        answers[mine] = cut
        printed.clear()
        before_other.clear()
        universe.nightly(tmp_path / lost, DAY, (other, mine), archive, broker=broker)
        assert unfinished in before_other[0][0], f"the {lost} session missing"


def test_the_broad_funds_and_their_london_twins_are_tickets_lines() -> None:
    """A fund the desk only reads for its rules, and its London twin, are among the first."""
    broad = [ln for ln in universe.UNIVERSE if ln.symbol in ("VTI", "CMOD")]
    assert {ln.symbol for ln in universe_broker.tickets((HELD, *broad))} == {"VTI", "CMOD"}
