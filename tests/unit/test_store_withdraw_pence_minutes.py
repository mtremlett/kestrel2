"""A day's short bars held in pence, against that day's own daily close and its own longer bars,
are taken out of what is read in both databases, rows kept; a real move stays (RB-854)."""

from __future__ import annotations

import runpy
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, history_write, keeper_live
from desk.bars import Source
from desk.lines import Line, held
from desk.spans import FIVE, SPANS, Five, Timed
from desk.store import Bar
from desk.store_withdraw import pence_stretches

PENCE, LEAPT, MERGED, RESTATED = (held("LSE", s) for s in ("AAL", "ADM", "BBY", "BMY"))
GEARED = held("LSE", "3CON")
DAYS = [date(2026, 12, n) for n in (3, 4, 7, 8, 9, 10)]
THE_DAY = date(2026, 12, 8)
SHORT = ("1m", "2m", FIVE, "10m")  #: the spans held in pence on the real store
LONGER = ("15m", "30m")  #: the broker's own, sound on that day


def _plant(store: Path, line: Line, daily: dict[date, str], short: str, longer: str) -> None:
    """The line's daily closes, and THE_DAY's bars of every span, as the store holds them."""
    with bars.writing(store, Source.IBKR) as round_:
        for day, close in daily.items():
            round_.daily(line, [Bar(day, *(Decimal(close),) * 4, 1000)])
    start = datetime.combine(THE_DAY, time(9), UTC)
    with bars.writing(store, Source.IBKR) as round_:
        for span, close in [(s, short) for s in SHORT] + [(s, longer) for s in LONGER]:
            marks = [start + timedelta(seconds=SPANS[span].seconds * n) for n in range(4)]
            price = (Decimal(close),) * 4
            if span == FIVE:
                round_.five(line, [Five(at, *price, 100) for at in marks])
            else:
                round_.timed(line, span, [Timed(span, at, *price, 100) for at in marks])


def _run(monkeypatch: pytest.MonkeyPatch, *words: str) -> None:
    """The program run as the seat runs it; a good end is exit 0 or none."""
    monkeypatch.setattr(sys, "argv", ["store_withdraw", *words])
    monkeypatch.delitem(sys.modules, "desk.store_withdraw", raising=False)
    try:
        runpy.run_module("desk.store_withdraw", run_name="__main__")
    except SystemExit as ended:
        assert not ended.code, ended.code


def _read(store: Path, line: Line) -> dict[str, int]:
    """How many of THE_DAY's bars of each span are read."""
    since = datetime.combine(THE_DAY, time(0), UTC)
    until = since + timedelta(1)
    out = {}
    for span in (*SHORT, *LONGER):
        try:
            got = (
                bars.five(store, line, since, until)
                if span == FIVE
                else bars.timed(store, line, span, since, until)
            )
        except LookupError:
            got = ()
        out[span] = len(got)
    return out


def _rows(file: Path, table: str) -> int:
    with closing(sqlite3.connect(file)) as raw:
        found = raw.execute(f"SELECT count(*) FROM {table} WHERE span != 'daily'")  # noqa: S608
        return int(found.fetchone()[0])


def test_a_day_of_short_bars_in_pence_is_withdrawn_in_both_databases_and_real_moves_stay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    store = tmp_path / bars.LIVE
    flat = dict.fromkeys(DAYS, "35.2")
    _plant(store, PENCE, flat, "3549", "35.49")  # 8 December 2026 as AAL is held
    # a real fourfold leap that day, in the daily close and every span alike
    _plant(store, LEAPT, {**dict.fromkeys(DAYS[:3], "10"), THE_DAY: "29"}, "40", "40")
    # consolidations: the daily closes stop at the day before, or stand on the other basis
    before = dict.fromkeys(DAYS[:3], "0.33")
    _plant(store, GEARED, before, "33", "33")  # 3CON, 23 December 2026: no daily close that day
    _plant(store, MERGED, before, "33", "33")
    _plant(store, RESTATED, flat, "0.352", "0.352")  # the daily closes restated, no bar with them
    keeper_live.roll(store)
    files = (store, tmp_path / bars.HISTORY)
    held_, full = [_rows(f, "bar") for f in files], dict.fromkeys((*SHORT, *LONGER), 4)

    _run(monkeypatch, "PENCE")
    assert _read(store, PENCE) == full, "nothing is written unless told"

    _run(monkeypatch, "PENCE", "WRITE")
    gone = {**dict.fromkeys(SHORT, 0), **dict.fromkeys(LONGER, 4)}
    assert _read(store, PENCE) == gone, "the day's bars in pence are still read"
    for line in (LEAPT, GEARED, MERGED, RESTATED):
        assert _read(store, line) == full, line.symbol
    assert [_rows(f, "bar") for f in files] == held_, "every row is kept"
    assert [_rows(f, "withdrawn") for f in files] == [16, 16], "marked in both databases"

    # the nightly roll-up and copy bring none of it back
    history_write.roll(store, PENCE, datetime(2026, 12, 11, 23, tzinfo=UTC))
    keeper_live.roll(store)
    assert _read(store, PENCE) == gone


@pytest.mark.parametrize(
    ("short", "longer", "named"),
    [("3520", "35.2", True), ("0.352", "35.2", True), ("40", "40", False)],
)
def test_a_span_a_hundredfold_either_way_off_the_close_is_named_beside_an_agreeing_one(
    short: str, longer: str, named: bool
) -> None:
    """Bars a hundredfold above or below the day's close are named when another span of the day
    stands within three times of it; a real move of a fraction, or no close held, is not."""
    at = datetime.combine(THE_DAY, time(9), UTC)
    spans = {
        "1m": [Timed("1m", at, *(Decimal(short),) * 4, 100)],
        "15m": [Timed("15m", at, *(Decimal(longer),) * 4, 100)],
    }
    found, _ = pence_stretches({THE_DAY: Decimal("35.2")}, spans, set())
    assert [span for span, *_ in found] == (["1m"] if named else [])
    told = [(THE_DAY, "1m"), (THE_DAY, "15m")]
    assert pence_stretches({}, spans, set())[1] == told, "no close held: could not tell"
    judged = pence_stretches({THE_DAY: Decimal("35.2")}, spans, {THE_DAY})
    assert judged == ([], told), "a recorded split or move is never judged"


@pytest.mark.parametrize(
    ("prices", "not_judged"),
    [
        ({"1m": ["3549"]}, ["1m"]),  # only one span held, in pence: no other to compare
        ({"1m": ["3549"], "15m": ["3549"]}, ["15m", "1m"]),  # every span in pence alike
        ({"1m": ["3549", "35.2"], "15m": ["35.2"]}, ["1m"]),  # some of a span's bars in pence
    ],
)
def test_a_span_in_pence_that_is_not_named_is_said_not_judged(
    prices: dict[str, list[str]], not_judged: list[str]
) -> None:
    """A span with bars a hundredfold off the day's close that is not named is reported by its
    day and span, never left out: the reads still hold those bars."""
    start = datetime.combine(THE_DAY, time(9), UTC)
    held_ = {
        span: [
            Timed(span, start + timedelta(seconds=SPANS[span].seconds * n), *(Decimal(p),) * 4, 1)
            for n, p in enumerate(quotes)
        ]
        for span, quotes in prices.items()
    }
    found, undecided = pence_stretches({THE_DAY: Decimal("35.2")}, held_, set())
    assert found == []
    assert sorted(span for _, span in undecided) == sorted(not_judged)
