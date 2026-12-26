"""The monitor: planted gaps filled and re-audited green; a gap no source fills named red."""

from __future__ import annotations

import ast
import json
import shutil
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from desk import backfill, bars, command, orders, quality, quality_rolloff, venues
from desk.gateway import Known, State
from desk.lines import LINES, POLLED_LINES, STUDIED
from desk.quality_kinds import TREAT, Finding, Kind
from desk.spans import FIVE, Five, Timed
from desk.store import Bar, Refused
from desk.store_parts import ASTRAY

SPY = next(line for line in LINES if line.symbol == "SPY")
ISF = next(line for line in LINES if line.symbol == "ISF")
TODAY = date(2026, 11, 17)
NOW = datetime.combine(TODAY, time(), UTC)
STAMP = "2026-11-17T00:00Z"
DAYS = [date(2026, 11, d) for d in (9, 10, 11, 12, 13, 16)]


@pytest.fixture(autouse=True)
def roomy_drive(monkeypatch: pytest.MonkeyPatch) -> None:
    """The monitor's disk check never reads this PC's real drive."""
    monkeypatch.setattr(shutil, "disk_usage", lambda _p: SimpleNamespace(total=100, free=50))


def bar(day: date) -> Bar:
    price = Decimal(600 + day.day)
    return Bar(day, price, price + 1, price - 1, price, 1000)


def refuse(_line: object, _day: date) -> Refused:
    return Refused("none")


def seeded(path: Path, planted: set[date]) -> Path:
    with bars.writing(path / bars.LIVE, bars.Source.IBKR) as held:
        held.days(SPY, [bar(d) for d in DAYS if d not in planted])
    return path / bars.LIVE


def test_the_hourly_table_counts_each_databases_wrong_unit_days_and_names_the_first(
    tmp_path: Path,
) -> None:
    """His 23 Dec: every price in either database checked, goal 0 unit faults, count told."""
    clean = seeded(tmp_path / "clean", set())
    pence = seeded(tmp_path / "pence", {DAYS[2]})
    with closing(sqlite3.connect(pence.with_name(bars.HISTORY))) as held, held:
        row = held.execute("SELECT * FROM bar WHERE at = ?", (DAYS[1].toordinal(),)).fetchone()
        under = [str(Decimal(p) / 100) for p in row[4:8]]
        held.execute(
            "INSERT INTO bar VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (*row[:3], DAYS[2].toordinal(), *under, *row[8:]),
        )
    assert any(ASTRAY in said for said in quality.audit(pence, SPY, NOW))  # the store's own check
    shown = quality.table({"live": pence}, [SPY], NOW)
    assert "live wrong units: 1, the first SPY 2026-11-11" in shown
    assert "live wrong units: 0" in quality.table({"live": clean}, [SPY], NOW)


def test_the_hourly_table_counts_each_databases_unexplained_three_times_days_and_names_the_first(
    tmp_path: Path,
) -> None:
    """RB-854: NVDA 4.8 times and MSTR 9 times in a day, no split, unseen by the table."""
    clean = seeded(tmp_path / "clean", set())
    jumped = seeded(tmp_path / "jumped", {DAYS[2]})
    with closing(sqlite3.connect(jumped.with_name(bars.HISTORY))) as held, held:
        row = held.execute("SELECT * FROM bar WHERE at = ?", (DAYS[1].toordinal(),)).fetchone()
        over = [str(Decimal(p) * Decimal("4.8")) for p in row[4:8]]
        held.execute(
            "INSERT INTO bar VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (*row[:3], DAYS[2].toordinal(), *over, *row[8:]),
        )
    shown = quality.table({"live": jumped}, [SPY], NOW)
    assert "live moves over three times: 1, the first SPY 2026-11-11" in shown, shown
    assert "live moves over three times: 0" in quality.table({"live": clean}, [SPY], NOW)


def test_planted_gaps_are_backfilled_and_the_line_is_green(tmp_path: Path) -> None:
    path = seeded(tmp_path, {DAYS[1], DAYS[3]})
    said = quality.monitor(path, [SPY], lambda _l, d: [bar(d)], lambda _l, _d: Refused("no"), NOW)
    assert (
        said == "quality: green, 1 lines, 2 bars backfilled, 1 rolled up, coverage 0.00 at " + STAMP
    )
    assert quality.gaps(path, [SPY], TODAY) == []
    assert quality.covered(path, [SPY], NOW) == ("coverage 0.00", True)


def test_every_line_the_quality_monitor_prints_ends_with_the_runs_own_time_green_or_red(
    tmp_path: Path,
) -> None:
    green = quality.monitor(seeded(tmp_path / "g", set()), [SPY], refuse, refuse, NOW)
    red = quality.monitor(seeded(tmp_path / "r", {DAYS[2]}), [SPY], refuse, refuse, NOW)
    assert green.startswith("quality: green, ") and green.endswith(" at " + STAMP)
    assert red.startswith("quality: RED, ") and red.endswith(" at " + STAMP)


def test_a_gap_with_five_minute_bars_is_rolled_up_from_them(tmp_path: Path) -> None:
    path = seeded(tmp_path, {DAYS[2]})
    start = datetime.combine(DAYS[2], time(14), UTC)
    price = Decimal(600)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.five(SPY, [Five(start, price, price + 1, price - 1, price, 10)])
    said = quality.monitor(path, [SPY], refuse, refuse, NOW)
    assert "1 bars backfilled" in said
    assert bars.sources(path, SPY, "daily")[bars.Source.ROLLUP_5M] == 1


def test_a_gap_no_source_fills_is_named_red(tmp_path: Path) -> None:
    path = seeded(tmp_path, {DAYS[2]})
    said = quality.monitor(path, [SPY], refuse, refuse, NOW)
    assert said.startswith(
        "quality: RED, 0 bars backfilled, 0 rolled up, coverage 0.00; SPY: 1 ses"
    )


def test_a_hole_a_source_refused_is_named_with_that_sources_words_in_the_red_line(
    tmp_path: Path,
) -> None:
    """The red line names each hole no source filled with every source's own words, so a refusal
    reads differently from an empty answer (pattern 10); past UNFILLED_SHOWN the rest is counted."""
    path = seeded(tmp_path, {DAYS[1], DAYS[2], DAYS[3], DAYS[4]})
    said = quality.monitor(path, [SPY], lambda _l, _d: Refused("pacing violation"), refuse, NOW)
    assert "unfilled 4: SPY 2026-11-10: no source gives it (IBKR paper: pacing violation;" in said
    assert "archive, backfilled: none" in said and "; and 1 more" in said
    empty = quality.monitor(
        seeded(tmp_path / "e", {DAYS[2]}), [SPY], lambda _l, _d: [], refuse, NOW
    )
    assert "IBKR paper: it gave no bar for the day" in empty


def test_a_hole_every_source_answered_empty_is_named_never_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A settled session every source in rank answered empty is kept with the sources and the day
    asked, named once, never red and not asked again until its keep ends (O231 (4)); a hole a
    source refused, one not yet settled, or one asked before a source was added, stays red."""
    asked: list[date] = []

    def empty(_line: object, day: date) -> list[Bar]:
        asked.append(day)
        return []

    path = seeded(tmp_path / "a", {DAYS[1], DAYS[3], DAYS[5]})
    at, price = datetime.combine(DAYS[0], time(15), UTC), Decimal(609)
    with bars.writing(path, bars.Source.IBKR) as held:  # five-minute bars held, none on a hole
        held.five(SPY, [Five(at, price, price, price, price, 10)])
    said = quality.monitor(path, [SPY], empty, empty, NOW)
    words = "asked 2026-11-17 of IBKR paper / archive, backfilled / rollup:5m"
    assert "RED" in said and "SPY: 1 sessions missing, the first 2026-11-16" in said
    assert said.endswith(
        f"; answered empty: SPY 2 sessions, the first 2026-11-10, {words} at {STAMP}"
    )
    first = len(asked)
    again = quality.monitor(path, [SPY], empty, empty, NOW)
    assert again.startswith(said.split("unfilled")[0] + "unfilled 1: SPY 2026-11-16")
    assert asked[first:] == [DAYS[5], DAYS[5]]  # the settled holes were never asked again
    assert len(backfill.answered(path, (), TODAY + backfill.EMPTY_KEPT - timedelta(1))) == 2
    assert (
        backfill.answered(path, (), TODAY + backfill.EMPTY_KEPT) == {}
    )  # asked again once kept long
    added = quality.monitor(path, [SPY], empty, empty, NOW, local=refuse)
    assert "SPY: 3 sessions missing, the first 2026-11-10" in added
    half = seeded(tmp_path / "b", {DAYS[1], DAYS[3]})
    said = quality.monitor(
        half, [SPY], lambda one, d: [] if d == DAYS[1] else refuse(one, d), empty, NOW
    )
    assert "SPY: 1 sessions missing, the first 2026-11-12" in said
    assert "answered empty: SPY 1 sessions, the first 2026-11-10" in said
    monkeypatch.setattr(bars, "rolled_day", lambda *_: Refused("a partial session"))
    said = quality.monitor(path := seeded(tmp_path / "c", {DAYS[1]}), [SPY], empty, empty, NOW)
    assert "SPY: 1 sessions missing" in said and backfill.answered(path, (), TODAY) == {}


def test_a_hole_is_one_rule_a_session_with_no_bar_and_no_suspension(tmp_path: Path) -> None:
    """The hover, the greenkeeper and the ladder's pre-flight read one rule of a hole: a session
    of the line's venue between two days, with no bar and no suspension (R-RUNGS-40)."""
    held = {DAYS[0], DAYS[2], DAYS[5]}
    assert SPY.holes(held, DAYS[0], DAYS[5]) == [DAYS[1], DAYS[3], DAYS[4]]
    shut = replace(SPY, suspended=frozenset({DAYS[3]}))
    assert shut.holes(held, DAYS[0], DAYS[5]) == [DAYS[1], DAYS[4]]
    path = seeded(tmp_path, {DAYS[3]})
    assert quality.gaps(path, [SPY], TODAY) == [(SPY, DAYS[3])]
    assert quality.gaps(path, [shut], TODAY) == []


def test_rolled_bars_are_built_and_a_pulled_bar_that_differs_is_red(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    start = datetime(2026, 11, 16, 15, 0, tzinfo=UTC)
    price = Decimal(600)
    half = [Timed("30m", start + timedelta(minutes=30 * n), price, price + 1, price - 1, price, 5)
            for n in range(2)]  # fmt: skip
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(SPY, "30m", half)
    first = quality.monitor(path, [SPY], refuse, refuse, NOW)
    assert (
        first
        == "quality: green, 1 lines, 0 bars backfilled, 2 rolled up, coverage 0.00 at " + STAMP
    )
    odd = Timed("1h", start, price, price + 3, price - 1, price + 2, 10)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(SPY, "1h", [odd])
    assert "rolled and held differ" in quality.monitor(path, [SPY], refuse, refuse, NOW)


def test_a_session_with_no_30m_bar_between_held_ones_is_named_red(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    price = Decimal(600)
    ends = [datetime(2026, 11, d, 15, 0, tzinfo=UTC) for d in (10, 13)]
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(SPY, "30m", [Timed("30m", t, price, price, price, price, 5) for t in ends])
    assert quality.thin(path, SPY, TODAY) == [
        "SPY: 2 sessions with no 30m bar, the first 2026-11-11, no source holds them yet"
    ]


def test_every_short_timeframe_is_audited_for_thin_sessions(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    price = Decimal(600)
    ends = [datetime(2026, 11, d, 15, 0, tzinfo=UTC) for d in (10, 13)]
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(SPY, "1m", [Timed("1m", t, price, price, price, price, 5) for t in ends])
        held.five(SPY, [Five(t, price, price, price, price, 5) for t in ends])
    assert quality.thin(path, SPY, TODAY) == [
        "SPY: 2 sessions with no 1m bar, the first 2026-11-11, no source holds them yet",
        "SPY: 2 sessions with no five-minute bar, the first 2026-11-11, no source holds them yet",
    ]


def test_five_minute_volume_over_the_daily_is_named_red(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    price = Decimal(600)
    marks = [datetime(2026, 11, d, 15, 0, tzinfo=UTC) for d in (10, 11)]
    with bars.writing(path, bars.Source.IBKR) as held:
        held.five(
            SPY,
            [
                Five(t, price, price, price, price, v)
                for t, v in zip(marks, (900, 2000), strict=True)
            ],
        )
    assert quality.volumes(path, SPY, TODAY) == [
        "SPY: 1 days with five-minute volume over the daily, first 2026-11-11"
    ]


def test_a_thin_session_says_which_finer_span_could_rebuild_it(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    price = Decimal(600)
    ends = [datetime(2026, 11, d, 15, 0, tzinfo=UTC) for d in (10, 11, 12, 13)]
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(SPY, "1m", [Timed("1m", t, price, price, price, price, 5) for t in ends])
        held.five(SPY, [Five(t, price, price, price, price, 5) for t in ends[::3]])
    assert quality.thin(path, SPY, TODAY) == [
        "SPY: 2 sessions with no five-minute bar, the first 2026-11-11, rollable from 1m"
    ]


def test_a_daily_series_mixing_adjustment_bases_is_named_red(tmp_path: Path) -> None:
    path = seeded(tmp_path, {DAYS[0]})
    assert quality.basis(path, SPY) == []
    with bars.writing(path, bars.Source.STOOQ_DAILY) as held:
        held.days(SPY, [bar(DAYS[0])])
    assert quality.basis(path, SPY) == [
        "SPY: daily series mixes bases: IBKR, old desk: stooq_store daily rows"
    ]


def test_todays_bar_is_green_once_its_venue_has_closed_and_named_while_open(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    with bars.writing(path, bars.Source.IBKR) as held:
        held.days(SPY, [bar(TODAY)])
    closed = datetime(2026, 11, 17, 22, 15, tzinfo=UTC)
    assert quality.audit(path, SPY, closed) == []
    assert quality.audit(path, SPY, datetime(2026, 11, 17, 12, 0, tzinfo=UTC)) == [
        "SPY: 2026-11-17 is not a closed session on the US calendar, or too early"
    ]


def test_a_drive_with_under_a_tenth_free_turns_the_monitor_red(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    path = seeded(tmp_path, set())
    for free, red in ((5, True), (50, False)):
        monkeypatch.setattr(
            shutil, "disk_usage", lambda _p, f=free: SimpleNamespace(total=100, free=f)
        )
        said = quality.monitor(path, [SPY], refuse, refuse, NOW)
        assert ("disk: 5% free" in said) is red


def test_five_minute_bars_missing_from_a_venues_last_session_are_pulled_from_the_broker_and_written(
    tmp_path: Path,
) -> None:
    isf, sgln = (next(ln for ln in LINES if ln.symbol == s) for s in ("ISF", "SGLN"))
    price, path = Decimal(10), tmp_path / bars.LIVE
    now, opened = datetime(2026, 11, 27, 21, tzinfo=UTC), datetime(2026, 11, 27, 8, tzinfo=UTC)
    day = [opened + timedelta(minutes=5 * n) for n in range(102)]
    with bars.writing(path, bars.Source.IBKR) as round_:
        for line, starts in {isf: day[:94], sgln: day[13:94]}.items():
            round_.five(line, [Five(t, price, price, price, price, 5) for t in starts])
    assert "bars missing in its venue's feed" in str(quality.cell(path, isf, "5m", now))

    def pull(_line: object, span: str) -> list[Five]:
        return [Five(t, price, price, price, price, 5) for t in day[94:]] if span == "5m" else []

    wrote = quality.fill_cells(path, [isf], ((bars.Source.IBKR, pull),), now)
    assert wrote == [f"ISF/5m: {bars.Source.IBKR.value}"]
    assert quality.cell(path, isf, "5m", now) is None


def test_rolloff_rows_writes_its_list_where_the_runner_job_reads_it(tmp_path: Path) -> None:
    seeded(tmp_path, set())
    old = tmp_path / "old"
    old.mkdir()
    head = "symbol,day,open,high,low,close,volume\n"
    (old / "held.csv").write_text(
        head + f"SPY,{DAYS[0]},{bar(DAYS[0]).open},{bar(DAYS[0]).high},"
        f"{bar(DAYS[0]).low},{bar(DAYS[0]).close},1000\n",
        "utf-8",
    )
    (old / "lacking.csv").write_text(head + "SPY,2026-11-30,1,2,0,1,5\n", "utf-8")
    (old / "store.parquet").write_bytes(b"\x00\xff")
    path = quality_rolloff.write_rolloff_rows(old, tmp_path, [SPY])
    assert path == tmp_path / "rolloff_rows.json"
    said = json.loads(path.read_text("utf-8"))
    assert [Path(p).name for p in said["safe"]] == ["held.csv"]
    assert [Path(p).name for p in said["kept"]] == ["lacking.csv", "store.parquet"]
    assert len(list(old.iterdir())) == 3


def test_an_archive_refusing_for_six_hours_turns_the_monitor_red(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    state = tmp_path / "archive.json"
    for since, red in ((NOW - timedelta(hours=7), True), (NOW - timedelta(hours=1), False)):
        state.write_text(f'{{"refusing_since": "{since.isoformat()}"}}', "utf-8")
        said = quality.monitor(path, [SPY], refuse, refuse, NOW)
        assert ("the price archive has refused every ask since" in said) is red


def _minutes(day: date, price: Decimal) -> list[Timed]:
    """Ten one-minute bars from the session's open."""
    open_ = venues.hours(SPY.venue, day).open
    return [Timed("1m", open_ + timedelta(minutes=n), price, price + 1, price - 1, price, 5)
            for n in range(10)]  # fmt: skip


def test_thin_five_minute_sessions_are_built_from_one_minute_bars(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    sessions, price = DAYS[:4], Decimal(600)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(SPY, "1m", [m for d in sessions for m in _minutes(d, price)])
        pulled = [m for d in (sessions[0], sessions[3]) for m in _minutes(d, price)[::5]]
        held.five(SPY, [Five(m.start, price, price + 1, price - 1, price, 25) for m in pulled])
    said = quality.monitor(path, [SPY], refuse, refuse, NOW)
    assert "no five-minute bar" not in said and "rolled and held differ" not in said
    assert bars.sources(path, SPY, FIVE)[bars.Source.ROLLUP_1M] == 4
    odd = _minutes(DAYS[4], price)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(SPY, "1m", odd)
        held.five(SPY, [Five(odd[0].start, price, price + 7, price - 1, price, 25)])
    assert "rolled and held differ" in quality.monitor(path, [SPY], refuse, refuse, NOW)


def test_hover_judges_every_span_and_the_alarm_tells_only_of_change(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    price, last = Decimal(600), datetime(2026, 11, 16, 15, tzinfo=UTC)
    spans = {
        "1m": last,
        "15m": last,
        "30m": last,
        "4h": last.replace(hour=12),
        "1h": last - timedelta(6),
    }
    with bars.writing(path, bars.Source.IBKR) as held:
        held.five(SPY, [Five(last, price, price, price, price, 5)])
        for span, at in spans.items():
            held.timed(SPY, span, [Timed(span, at, price, price, price, price, 5)])
    said, ok = quality.hover({"live": path}, [SPY], NOW)
    assert said.startswith("data quality: 75% fresh, 1 faults, 1 gaps, worst live/SPY/")
    assert not ok
    assert "; stale spans live/1h" in said and "live/daily" not in said.split("; stale")[1]
    assert "(gap): holds no bar" in said or "(stale): newest" in said
    odd = replace(SPY, symbol="ZZZ")  # a line first in order, but not golden: SPY's fault leads
    assert "worst live/SPY/" in quality.hover({"live": path}, [odd, SPY], NOW)[0]
    assert "live golden: SPY/" in quality.table({"live": path}, [SPY], NOW)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(SPY, "1h", [Timed("1h", last, price, price, price, price, 5)])
        held.timed(
            SPY,
            "1wk",
            [Timed("1wk", datetime(2026, 11, 9, tzinfo=UTC), price, price, price, price, 5)],
        )
    shown = quality.table({"live": path}, [SPY], NOW)
    assert "live/1h: 100% fresh, 0 faults, 0 gaps" in shown
    assert "live golden: green" in shown
    assert shown.endswith("live sources: IBKR paper 1; replaced: none")
    assert quality.hover({"live": path}, [SPY], NOW) == (
        "data quality: 100% fresh, 0 faults, 0 gaps, worst none",
        True,
    )
    assert quality.databases(tmp_path) == {
        bars.HISTORY: tmp_path / bars.HISTORY,
        bars.LIVE: tmp_path / bars.LIVE,
    }
    holed = seeded(tmp_path / "holed", {date(2026, 11, 12)})
    assert quality.cell(holed, SPY, "daily", NOW) == "1 sessions missing, the first 2026-11-12"
    assert (cell := quality.cell(holed, SPY, "daily", NOW)) and cell.kind is Kind.HOLE
    said, ok = quality.hover({"live": holed}, [SPY], NOW)
    assert not ok and "stale spans live/daily" in said  # a golden line's missing day is red
    assert quality.escalate("gap", frozenset({"gap"})) == "sonnet"
    assert quality.escalate("hole", frozenset({"gap"})) == "opus"
    first = quality.alarm(None, None, False, Finding("SPY/1h", Kind.GAP), NOW)
    assert first == (NOW, NOW, "data quality RED: SPY/1h")
    soon = NOW + timedelta(minutes=10)
    assert quality.alarm(*first[:2], False, Finding("SPY/1h", Kind.GAP), soon) == (NOW, NOW, None)
    later = NOW + timedelta(minutes=31)
    assert (
        quality.alarm(NOW, NOW, False, Finding("x", Kind.GAP), later)[2]
        == "data quality still RED: x"
    )
    assert quality.alarm(
        NOW, later, True, Finding("", Kind.FRESH), later + timedelta(minutes=9)
    ) == (
        None,
        None,
        "back to green, red for 40 minutes",
    )
    assert quality.alarm(None, None, True, Finding("", Kind.FRESH), later) == (None, None, None)
    state = tmp_path / "alarm.json"
    gap = Finding("worst market_history.db/VUAG/1d (gap): holds no bar", Kind.GAP)
    sent = [
        quality.watch(state, gap, ok, at) for ok, at in ((False, NOW), (False, soon), (True, later))
    ]
    assert sent == [
        f"data quality RED: {gap} (wakes opus: gap)",
        None,
        "back to green, red for 31 minutes",
    ]
    assert quality.watch(state, Finding("", Kind.FRESH), True, later) is None
    again = quality.watch(state, gap, False, later)  # a kind now seen
    assert again == f"data quality RED: {gap} (wakes sonnet: gap)"
    with pytest.raises(ValueError, match="names no worst"):
        quality.watch(tmp_path / "new.json", Finding("", Kind.FRESH), False, later)
    assert quality.announce("l", "x") == "l\nSEND: x\n"
    assert quality.announce("l", None) == "l\n"


def test_the_hovers_cells_are_one_list_each_span_judged_once(tmp_path: Path) -> None:
    live = seeded(tmp_path, set())
    paths = {"long": tmp_path / bars.HISTORY, "short": live}
    cells = quality.judged(paths, [SPY], NOW)
    judged = [(c.db, c.span) for c in cells]
    assert len(judged) == len(set(judged))
    assert [d for d, s in judged if s == "1h"] == ["long"]  # the file both reach, judged once
    assert sorted(d for d, s in judged if s == "5m") == ["long", "short"]
    said = quality.hover(paths, [SPY], NOW)[0]
    share = 100 * sum(c.why is None for c in cells) // len(cells)
    assert said.startswith(f"data quality: {share}% fresh")
    shown = quality.table(paths, (line for line in [SPY]), NOW)
    assert "long/1h:" in shown and "short/1h:" not in shown and "short/5m:" in shown


def test_an_unreachable_broker_makes_the_hover_unknown_never_fresh(tmp_path: Path) -> None:
    path, shut = seeded(tmp_path, set()), Known(State.RESTARTING, "the Gateway restarts at 03:00")
    green = quality.hover({"live": path}, [SPY], NOW, Known(State.READY, "ready"))
    assert green == quality.hover({"live": path}, [SPY], NOW)  # a reachable broker: today's line
    since = NOW - timedelta(hours=3)
    said, ok = quality.hover({"live": path}, [SPY], NOW, shut, since)
    assert not ok and "fresh" not in said and "green" not in said
    assert said == (f"data quality UNKNOWN: broker unreachable since {since:%H:%M}: {shut.words}")
    state = tmp_path / "alarm.json"
    assert quality.watch(state, said, False, NOW, since) is None
    assert quality.silent_since(state, shut, NOW) == since
    assert quality.silent_since(state, Known(State.READY, "ready"), NOW) is None


def test_the_gateways_own_restart_reads_unknown_and_ends_the_hover_clean_with_no_alarm(
    tmp_path: Path,
) -> None:
    path, shut = seeded(tmp_path, set()), Known(State.RESTARTING, "the Gateway restarts at 03:00")
    since = NOW.replace(hour=2, minute=58)
    said, ok = quality.hover({"live": path}, [SPY], NOW, shut, since)
    assert not ok and said.startswith("data quality UNKNOWN") and "02:58" in said  # never green
    assert quality.quiet(said)  # so the command exits 0
    state = tmp_path / "alarm.json"
    assert quality.watch(state, said, ok, NOW, since) is None  # no alarm, however often
    assert quality.watch(state, said, ok, NOW + timedelta(minutes=5), since) is None
    gone = quality.hover({"live": path}, [SPY], NOW, Known(State.HIS, "port closed"), since)[0]
    assert not quality.quiet(gone) and gone.startswith("data quality RED")


def test_a_gateway_down_past_its_restart_reads_red_on_the_hover_naming_since_when(
    tmp_path: Path,
) -> None:
    path, shut = seeded(tmp_path, set()), Known(State.HIS, "the paper Gateway's port is closed")
    since = NOW.replace(hour=9, minute=18)
    said, ok = quality.hover({"live": path}, [SPY], since + timedelta(minutes=22), shut, since)
    assert not ok and said == f"data quality RED: broker unreachable since 09:18: {shut.words}"
    state = tmp_path / "alarm.json"
    first = quality.watch(state, said, ok, NOW, since)
    assert (
        first
        == f"data quality RED: broker unreachable since 09:18: {shut.words} (wakes opus: unknown)"
    )
    assert quality.watch(state, said, ok, NOW + timedelta(minutes=5), since) is None  # once


def test_a_round_that_kept_no_line_makes_the_hover_unknown(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    farm = "HMDS data farm connection is broken:ushmds"
    ask = [
        (
            NOW - timedelta(minutes=m),
            f"London: five-minute round: {k} of 13 lines kept, 0 of "
            f"them with faults listed, {13 - k} refused by the broker ({farm}); late",
        )
        for m, k in ((15, 13), (10, 0), (5, 0), (0, 0))
    ]
    folder = tmp_path / "receipts"
    folder.mkdir()
    rows = [
        json.dumps({"at": at.isoformat(), "done": [said], "missed": [], "pad": "x" * 40000})
        for at, said in ask
    ]
    other = "New: five-minute round: 9 of 9 lines kept, 0 of them with faults listed, 0 refused"
    rows.append(json.dumps({"at": NOW.isoformat(), "done": [other], "missed": []}))
    (folder / f"{TODAY}.jsonl").write_text("".join(f"{r}\n" for r in rows), "utf-8")
    empty = quality.emptied(tmp_path, NOW)
    assert empty is not None and empty[0] == NOW - timedelta(minutes=10)  # since the first empty
    said, ok = quality.hover({"live": path}, [SPY], NOW, emptied=empty)
    assert not ok and "fresh" not in said
    assert said == (
        f"data quality UNKNOWN: London round kept no line since {empty[0].isoformat()}: {farm}"
    )
    (folder / f"{TODAY}.jsonl").write_text(f"{rows[0]}\n", "utf-8")
    assert quality.emptied(tmp_path, NOW) is None  # a round that kept its lines
    assert quality.hover({"live": path}, [SPY], NOW, emptied=None) == quality.hover(
        {"live": path}, [SPY], NOW
    )


def test_a_venue_wide_hole_inside_a_held_session_is_named_and_one_quiet_line_is_not(
    tmp_path: Path,
) -> None:
    isf, sgln = (next(ln for ln in LINES if ln.symbol == s) for s in ("ISF", "SGLN"))
    price, path = Decimal(10), tmp_path / bars.LIVE
    now, opened = datetime(2026, 11, 27, 21, tzinfo=UTC), datetime(2026, 11, 27, 8, tzinfo=UTC)
    day = [opened + timedelta(minutes=5 * n) for n in range(102)]  # 08:00 to 16:25: the session
    held = {isf: day[:94], sgln: day[13:94]}  # both stop at 15:45 (the outage); SGLN starts late
    with bars.writing(path, bars.Source.IBKR) as round_:
        for line, starts in held.items():
            round_.five(line, [Five(t, price, price, price, price, 5) for t in starts])
    said = "8 bars missing in its venue's feed, the first on 2026-11-27"
    assert quality.cell(path, isf, "5m", now) == quality.cell(path, sgln, "5m", now) == said
    assert (found := quality.cell(path, isf, "5m", now)) and found.kind is Kind.OUTAGE
    with bars.writing(path, bars.Source.IBKR) as round_:  # the broker's bars into the hole
        round_.five(isf, [Five(t, price, price, price, price, 5) for t in day[94:]])
    assert quality.cell(path, isf, "5m", now) is None
    assert quality.cell(path, sgln, "5m", now) is None  # its quiet morning and tail are its own


def test_a_studied_line_holding_bars_shows_the_venues_feed_ran(tmp_path: Path) -> None:
    isf, sgln, ai3 = (
        next(ln for ln in POLLED_LINES if ln.symbol == s) for s in ("ISF", "SGLN", "AI3")
    )
    price, path = Decimal(10), tmp_path / bars.LIVE
    now, opened = datetime(2026, 11, 27, 21, tzinfo=UTC), datetime(2026, 11, 27, 8, tzinfo=UTC)
    day = [opened + timedelta(minutes=5 * n) for n in range(102)]  # 08:00 to 16:25
    held = {isf: day[:94], sgln: day[:94], ai3: day}  # the traded two stop at 15:45
    with bars.writing(path, bars.Source.IBKR) as round_:
        for line, starts in held.items():
            round_.five(line, [Five(t, price, price, price, price, 5) for t in starts])
    assert ai3 not in LINES and ai3.venue == isf.venue
    assert quality.cell(path, isf, "5m", now) is None


def test_the_register_names_the_source_of_each_newest_bar(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    assert quality.register(path, [SPY]) == ("IBKR paper 1", [])
    with bars.writing(path, bars.Source.BACKFILL) as held:
        held.days(SPY, [bar(date(2026, 11, 17))])
    assert quality.register(path, [SPY]) == ("archive, backfilled 1", ["SPY: archive, backfilled"])


def test_the_register_command_names_a_studied_lines_archive_bar_as_replaced(tmp_path: Path) -> None:
    studied = STUDIED[0]
    with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR) as held:
        for line in POLLED_LINES:
            held.days(line, [bar(DAYS[0])])
    with bars.writing(tmp_path / bars.LIVE, bars.Source.BACKFILL) as held:
        held.days(studied, [bar(DAYS[1])])
    assert studied not in LINES
    assert quality.registered(tmp_path) == (
        f"sources: IBKR paper {len(POLLED_LINES) - 1}, archive, backfilled 1; "
        f"replaced: {studied.symbol}: archive, backfilled"
    )


def test_a_held_close_is_checked_against_the_brokers_price_of_record(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    held = bar(DAYS[0])
    assert quality.against_record(path, SPY, held) == []
    off = Bar(held.day, held.open, held.high, held.low, held.close + 20, 1)
    assert "held close" in quality.against_record(path, SPY, off)[0]
    assert "no daily bar" in quality.against_record(path, SPY, bar(date(2026, 11, 20)))[0]


def test_the_daily_check_asks_the_broker_for_each_line(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    day = quality._last_session(SPY, NOW)
    held = {b.day: b for b in bars.daily(path, SPY)}
    if day in held:
        assert quality.check_records(path, [SPY], lambda _l, _d: [held[day]], NOW) == []
    assert "gave no bar" in quality.check_records(path, [SPY], lambda _l, _d: [], NOW)[0]


def test_a_session_every_source_answered_empty_is_no_trade_and_one_source_missing_stays_stale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    at = datetime(2026, 11, 13, 15, tzinfo=UTC)
    every, *short = (
        _answered_empty(tmp_path / str(n), at, sources)
        for n, sources in enumerate((backfill.PULL_SOURCES, *((s,) for s in backfill.PULL_SOURCES)))
    )
    assert every is not None and "NO TRADE" in every and TREAT[every.kind].green
    assert all(s.value in every for s in backfill.PULL_SOURCES) and str(TODAY) in every
    assert all(one is not None and one.kind is Kind.STALE for one in short)
    for why, green in ((every, True), (short[0], False)):  # the table and hover count it green
        cells = [quality.Judged("hot", SPY, "1h", why)]
        monkeypatch.setattr(quality, "judged", lambda *_a, held=cells: held)
        said, ok = quality.hover({}, [], NOW)
        assert ok is green and ("100% fresh" in said) is green
    buy = orders.Order("o", ISF, 1, P, Decimal(1), P - 1)  # no buy goes through: the bar's age
    with pytest.raises(orders.Refused, match="ISF"):  # still refuses it, never the light
        orders.gate(
            buy, orders.Settings(capital=P * 99), {}, price_age=NOW - at, bar=timedelta(hours=1)
        )


def _answered_empty(home: Path, at: datetime, sources: tuple[bars.Source, ...]) -> Finding | None:
    """ISF's hour cell, its one bar from `at`, after `sources` answered empty today: the bar
    keeps its real age whatever the verdict."""
    path = home / bars.LIVE
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(ISF, "1h", [Timed("1h", at, P, P, P, P, 5)])
    backfill.keep_cell_empty(path, ISF, "1h", sources, TODAY)
    assert getattr(quality.behind(path, ISF, "1h", NOW), "kind", None) is Kind.STALE
    return quality.cell(path, ISF, "1h", NOW)


P = Decimal(600)
BEHIND = [Timed("15m", datetime(2026, 11, 13, 15, tzinfo=UTC), P, P, P, P, 5)]


@pytest.mark.parametrize("broker", [Refused("no"), BEHIND])  # refusing, or answering behind
def test_a_failing_feed_is_replaced_from_the_ranked_second_source(
    tmp_path: Path, broker: object
) -> None:
    path, asked = seeded(tmp_path, set()), []
    start = datetime(2026, 11, 16, 15, 0, tzinfo=UTC)
    one = Decimal(600)

    def pull(name: str, answer: object):  # type: ignore[no-untyped-def]
        def ask(_line: object, span: str) -> object:
            asked.append((name, span))
            return answer

        return ask

    here = [Timed("15m", start, one, one, one, one, 5)]
    pulls = (
        (bars.Source.IBKR, pull("broker", broker)),
        (bars.Source.BACKFILL, pull("archive", here)),
    )
    wrote = quality.fill_cells(path, [SPY], pulls, NOW)
    assert ("broker", "15m") in asked and ("archive", "15m") in asked
    assert "SPY/15m: archive, backfilled" in wrote and quality.cell(path, SPY, "15m", NOW) is None
    asked.clear()
    quality.fill_cells(path, [SPY], pulls, NOW)
    assert ("archive", "15m") not in asked and ("broker", "15m") not in asked


def _rested(tmp: Path, archive: object) -> None:
    path, broker = seeded(tmp, set()), Mock(return_value=[])
    link = Mock(return_value=Refused("the broker was not asked: down"))
    pulls = ((bars.Source.IBKR, broker), (bars.Source.BACKFILL, Mock(return_value=archive)))
    quality.fill_cells(path, [SPY], pulls, NOW)
    first = broker.call_count
    for day in (0, 0, 1):  # the second and third passes ask nothing; tomorrow asks again
        quality.fill_cells(path, [SPY], pulls, NOW + timedelta(day))
    assert first and broker.call_count == 2 * first
    for _ in range(2):  # a link's fault is asked again on every pass
        quality.fill_cells(path, [SPY], ((bars.Source.IBKR, link), pulls[1]), NOW + timedelta(2))
    assert link.call_count == 2 * first


def test_an_intraday_cell_every_pull_answered_empty_is_not_asked_again_that_day(
    tmp_path: Path,
) -> None:
    _rested(tmp_path, [])


def test_an_intraday_cell_no_source_holds_rests_until_a_new_bar_is_due_while_a_link_fault_is_asked_again(  # noqa: E501
    tmp_path: Path,
) -> None:
    _rested(tmp_path, Refused("Holds: the archive gave no answer", holds_none=True))


def test_a_stale_hourly_span_is_filled_then_judged_fresh(tmp_path: Path) -> None:
    path, one = seeded(tmp_path, set()), Decimal(600)
    isf = next(line for line in LINES if line.symbol == "ISF")
    old, new = datetime(2026, 11, 10, 15, tzinfo=UTC), datetime(2026, 11, 16, 15, tzinfo=UTC)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(isf, "1h", [Timed("1h", old, one, one, one, one, 5)])
    assert "newest 2026-11-10" in str(quality.cell(path, isf, "1h", NOW))

    def pull(_line: object, _span: str) -> list[Timed]:
        return [Timed("1h", new, one, one, one, one, 5)]

    wrote = quality.fill_cells(path, [isf], ((bars.Source.IBKR, pull),), NOW)
    assert any(w.startswith("ISF/1h:") for w in wrote)
    assert quality.cell(path, isf, "1h", NOW) is None


def test_a_us_hour_cell_is_rolled_from_its_five_minute_bars_never_asked_of_the_archive(
    tmp_path: Path,
) -> None:
    path, one, asked = seeded(tmp_path, set()), Decimal(600), []
    day = datetime(2026, 11, 16, 14, 30, tzinfo=UTC)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(
            SPY, "1h", [Timed("1h", datetime(2026, 11, 10, 15, tzinfo=UTC), one, one, one, one, 5)]
        )
        held.five(
            SPY, [Five(day + timedelta(minutes=5 * n), one, one, one, one, 5) for n in range(12)]
        )

    def pull(_line: object, span: str) -> Refused:
        asked.append(span)
        return Refused("the archive never writes a US hour")

    for _ in range(2):  # 5m -> 30m, then 30m -> 1h
        quality.monitor(path, [SPY], refuse, refuse, NOW, ((bars.Source.BACKFILL, pull),))
    assert "1h" not in asked
    assert quality.cell(path, SPY, "1h", NOW) is None


def test_a_record_run_keeps_its_one_line_for_the_preflight(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(quality, "LINES", (SPY,))
    held = {b.day: b for b in bars.daily(seeded(tmp_path, set()), SPY)}
    day = quality._last_session(SPY, NOW)
    off = replace(held[day], close=held[day].close + 20)
    assert quality.record_run(tmp_path, lambda _l, _d: [held[day]], NOW).startswith("green at ")
    assert command._record(tmp_path, "quality.record").startswith("green at ")
    assert quality.record_run(tmp_path, lambda _l, _d: [off], NOW).startswith("RED: ")
    with pytest.raises(ValueError, match="RED: SPY"):
        command._record(tmp_path, "quality.record")


def test_every_line_of_the_quality_record_ends_with_the_runs_own_time_green_or_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(quality, "LINES", (SPY,))
    day = quality._last_session(SPY, NOW)
    held = {b.day: b for b in bars.daily(seeded(tmp_path, set()), SPY)}[day]
    off = replace(held, close=held.close + 20)
    quality.record_run(tmp_path, lambda _l, _d: [held], NOW)
    quality.record_run(tmp_path, lambda _l, _d: [off], NOW)
    green, red = (tmp_path / "quality.record").read_text("utf-8").splitlines()
    assert green == "green at 2026-11-17T00:00Z"
    assert red.startswith("RED: SPY") and red.endswith(" at 2026-11-17T00:00Z")


def test_the_monitor_watches_every_polled_line_and_the_record_only_the_traded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    studied = next(line for line in POLLED_LINES if line not in LINES)
    watched: list[tuple[object, ...]] = []

    def listen(_path: Path, lines: tuple[object, ...], *_rest: object) -> list[str]:
        watched.append(tuple(lines))
        return []

    monkeypatch.setattr(backfill, "_broker", lambda _h, _n: refuse)
    monkeypatch.setattr(quality, "POLLED_LINES", (SPY, studied))
    monkeypatch.setattr(quality, "LINES", (SPY,))
    monkeypatch.setattr(
        quality,
        "monitor",
        lambda *a: Finding(" green,", Kind.FAULT if listen(*a[:2]) else Kind.FRESH),
    )
    monkeypatch.setattr(quality, "check_records", listen)
    quality.run(tmp_path, NOW)
    quality.record_run(tmp_path, refuse, NOW)
    assert watched == [(SPY, studied), (SPY,)]


def test_a_monitor_past_its_limit_cuts_a_step_part_way_and_reads_red_naming_the_lines_left(
    tmp_path: Path,
) -> None:
    path = seeded(tmp_path, set())
    spent = [0.0]

    def slow(_line: object, _span: object) -> Refused:
        spent[0] += 10.0  # one pull outlasts the whole limit
        return Refused("slow")

    pair = [SPY, next(line for line in LINES if line.symbol != "SPY")]
    said = quality.monitor(
        path,
        pair,
        refuse,
        refuse,
        NOW,
        [(bars.Source.IBKR, slow)],
        limit=5.0,
        clock=lambda: spent[0],
    )
    assert said.startswith("quality: RED, ")
    assert f"step not reached: fill cells: {pair[1].symbol}" in said


def test_only_the_named_per_line_readers_read_the_quality_score_and_no_sizing_gate_or_halt_does(
    pytestconfig: pytest.Config,
) -> None:
    """DQ-07: a quality fault parks its own line, never sizes or limits across the board."""
    root = pytestconfig.rootpath
    score, found = {"desk.quality", "desk.coverage"}, set()
    for path in [*root.glob("desk/**/*.py"), *root.glob("lab/**/*.py")]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names: set[str] = set()
            if isinstance(node, ast.Import):
                names = {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = {node.module} | {f"{node.module}.{a.name}" for a in node.names}
            if names & score and path.stem not in ("quality", "coverage"):
                found.add(path.relative_to(root).as_posix())
    assert found == set(quality.READERS)
    gate = {"risk", "halt", "orders", "sizing", "day_send"}
    assert not gate & {Path(reader).stem for reader in quality.READERS}


def test_a_week_missing_mid_history_in_the_long_databases_one_minute_bars_reads_red_naming_its_first_session(  # noqa: E501 - the card names this test
    tmp_path: Path,
) -> None:
    """The nightly check reads both databases: sessions missing between a line's first and newest
    one-minute bar in the long database are red, named by line, span and first session; once
    they are held, green."""
    spy = next(line for line in LINES if line.symbol == "SPY")
    now = datetime.combine(date(2026, 11, 17), time(), UTC)
    price = Decimal(600)

    def none(_line: object, _day: date) -> Refused:
        return Refused("none")

    def minutes(*days: int) -> list[Timed]:
        ends = [datetime(2026, 11, d, 15, 0, tzinfo=UTC) for d in days]
        return [Timed("1m", t, price, price, price, price, 5) for t in ends]

    with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR) as held:
        held.days(
            spy,
            [
                Bar(date(2026, 11, d), price, price, price, price, 1000)
                for d in (10, 11, 12, 13, 16)
            ],
        )
    with bars.writing(tmp_path / bars.HISTORY, bars.Source.IBKR) as held:
        held.timed(spy, "1m", minutes(10, 13))
    said = quality.monitor(tmp_path / bars.LIVE, [spy], none, none, now)
    assert said.startswith("quality: RED, ")
    assert "SPY: 2 sessions with no 1m bar, the first 2026-11-11" in said
    with bars.writing(tmp_path / bars.HISTORY, bars.Source.IBKR) as held:
        held.timed(spy, "1m", minutes(11, 12))
    assert quality.monitor(tmp_path / bars.LIVE, [spy], none, none, now).startswith(
        "quality: green, "
    )
