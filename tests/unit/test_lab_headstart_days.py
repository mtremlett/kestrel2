"""The old database's daily rows enter the fast store: the daily rows alone, a fresh day wins and
a disagreement is said, and a second run adds nothing."""

from __future__ import annotations

import re
import shutil
import sqlite3
import zipfile
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pyarrow as pa  # type: ignore[import-untyped]  # ships no stubs
import pyarrow.parquet as pq  # type: ignore[import-untyped]  # ships no stubs
import pytest

from desk import archive, backfill, bars, history, quality, venues
from desk.bars import Five, Source
from desk.lines import LINES, TAG, Line
from desk.store import Bar, Refused
from lab import headstart_days, headstart_hours

BA = Line("BA", "US", "USD", 1)
DAYS = venues.sessions("US", date(2026, 8, 3), date(2026, 11, 12))
TODAY = date(2026, 11, 13)
ONE = partial(headstart_days.one, day=TODAY)
SHAPE = "(ticker, timeframe, ts, open, high, low, close, volume)"


def _row(ticker: str, frame: str, day: date, close: float) -> tuple[object, ...]:
    return ticker, frame, f"{day}T00:00:00+00:00", close - 1, close + 1, close - 2, close, 9


def _old(path: Path) -> None:
    daily = [_row("BA", "1d", day, 100 + n) for n, day in enumerate(DAYS)]
    daily.append(_row("BA", "5m", DAYS[0], 555))  # intraday: not a daily row
    with closing(sqlite3.connect(path)) as made:
        for table in ("ohlcv", "ohlcv_quarantine", "ohlcv_unit_drift_backup"):
            made.execute(f"CREATE TABLE {table} {SHAPE}")
        made.executemany("INSERT INTO ohlcv VALUES (?,?,?,?,?,?,?,?)", daily)
        bad = [_row("BA", "1d", date(2026, 7, 1), 999), _row("BA", "1d", DAYS[3], 999)]
        for table in ("ohlcv_quarantine", "ohlcv_unit_drift_backup"):
            made.executemany(f"INSERT INTO {table} VALUES (?,?,?,?,?,?,?,?)", bad)  # noqa: S608  # fixed names
        made.commit()


def _fresh(day: date, close: str) -> Bar:
    c = Decimal(close)
    return Bar(day, c - 1, c + 1, c - 2, c, 9)


def test_the_daily_rows_alone_enter_a_fresh_day_wins_and_a_second_run_adds_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    old, path = tmp_path / "old.db", tmp_path / "market.db"
    _old(old)
    held = [_fresh(day, str(100 + n)) for n, day in enumerate(DAYS) if n >= len(DAYS) - 5]
    held[0] = _fresh(held[0].day, str(Decimal(held[0].close) + Decimal("0.5")))  # they disagree
    with bars.writing(path) as round_:
        round_.daily(BA, held)
    said = headstart_days.main(old, path, [BA], ONE)
    kept = {bar.day: bar for bar in bars.daily(path, BA)}
    assert set(kept) == set(DAYS)  # no quarantined day, and no 5m row read as a day
    assert kept[held[0].day] == held[0]  # the fresh one stays
    assert kept[DAYS[10]].close == Decimal(110)
    assert bars.sources(path, BA, bars.DAILY) == {
        Source.ARCHIVE: 5,
        Source.MTT_DB: len(DAYS) - 5,
    }
    assert f"BA: {len(DAYS) - 5} days filled from {DAYS[0]}" in said
    assert "1 of 5 days held differ" in said
    assert ": 0 days filled" in (headstart_days.main(old, path, [BA], ONE))
    assert capsys.readouterr().out.count("BA:") == 2


def _stooq(folder: Path, scale: float) -> None:
    """stooq_store's daily file of BA: every session, one row spoilt, prices times scale."""
    file = folder / "freq=d/market=us/ticker=BA.US/part.parquet"
    file.parent.mkdir(parents=True)
    at = [datetime(d.year, d.month, d.day) for d in DAYS]
    close = [(100 + n) * scale for n in range(len(DAYS))]
    state = ["SPIKE-REVERSAL" if n == 3 else "OK" for n in range(len(DAYS))]
    prices = dict.fromkeys(("open", "high", "low", "close"), close)
    cols = {"ts": at, **prices, "volume": [9] * len(at)}
    pq.write_table(pa.table({**cols, "row_state": state}), file)


def test_stooq_stores_daily_rows_enter_under_their_source_but_not_adjusted_ones(
    tmp_path: Path,
) -> None:
    held = [_fresh(day, str(100 + n)) for n, day in enumerate(DAYS) if n >= len(DAYS) - 30]
    path = tmp_path / "market.db"
    with bars.writing(path) as round_:
        round_.daily(BA, held)
    _stooq(tmp_path / "adjusted", 0.8)
    _stooq(tmp_path / "traded", 1)
    said = headstart_days.main(tmp_path / "adjusted", path, [BA], ONE)
    assert "refused" in said
    assert "the one store would park it" in said
    assert headstart_days.main(tmp_path / "traded", path, [BA], ONE).startswith("BA: ")
    assert bars.sources(path, BA, bars.DAILY)[Source.STOOQ_DAILY] == len(DAYS) - 30 - 1
    assert DAYS[3] not in {bar.day for bar in bars.daily(path, BA)}  # the spoilt row stays out


def test_ibkr_stores_daily_rows_enter_under_the_brokers_source(tmp_path: Path) -> None:
    folder, path = tmp_path / "ibkr", tmp_path / "market.db"
    _stooq(folder, 1)
    (folder / "freq=d/market=us/ticker=BA.US/fetch.json").write_text("{}", encoding="utf-8")
    with bars.writing(path) as round_:
        round_.daily(
            BA, [_fresh(d, str(100 + n)) for n, d in enumerate(DAYS) if n >= len(DAYS) - 5]
        )
    assert headstart_days.main(folder, path, [BA], ONE).startswith("BA: ")
    assert bars.sources(path, BA, bars.DAILY)[Source.IBKR_DAILY] == len(DAYS) - 6
    assert ": 0 days filled" in (headstart_days.main(folder, path, [BA], ONE))


def test_the_matrices_daily_arrays_enter_under_their_source_and_a_hole_is_left(
    tmp_path: Path,
) -> None:
    folder, path = tmp_path / "matrix", tmp_path / "market.db"
    folder.mkdir()
    stamps = [
        int((datetime(d.year, d.month, d.day) - datetime(1970, 1, 1)).total_seconds() * 1000)
        for d in DAYS
    ]
    close = np.array([100.0 + n for n in range(len(DAYS))])
    table = np.array([close - 1, close + 1, close - 2, close, np.full(len(DAYS), 9.0)])
    table[3, 3] = np.nan  # a hole: that day has no bar
    np.save(folder / "BA.US_1d_ts.npy", np.array(stamps))
    np.save(folder / "BA.US_1d_ohlcv.npy", table)
    with bars.writing(path) as round_:
        round_.daily(
            BA, [_fresh(d, str(100 + n)) for n, d in enumerate(DAYS) if n >= len(DAYS) - 5]
        )
    said = headstart_days.main(folder, path, [BA], ONE)
    assert f"BA: {len(DAYS) - 6} days filled from {DAYS[0]}" in said
    assert bars.sources(path, BA, bars.DAILY) == {
        Source.ARCHIVE: 5,
        Source.MATRIX_DAILY: len(DAYS) - 6,
    }
    assert ": 0 days filled" in (headstart_days.main(folder, path, [BA], ONE))


def test_mark_the_trends_daily_files_enter_under_their_source_and_a_hole_is_left(
    tmp_path: Path,
) -> None:
    folder, path = tmp_path / "trend", tmp_path / "market.db"
    folder.mkdir()
    close = [100.0 + n for n in range(len(DAYS))]
    close[3] = None  # type: ignore[call-overload]  # a hole: that day has no bar
    frame = {
        "Open": [c and c - 1 for c in close],
        "High": [c and c + 1 for c in close],
        "Low": [c and c - 2 for c in close],
        "Close": close,
        "Volume": [9] * len(DAYS),
        "DATE": [datetime(d.year, d.month, d.day) for d in DAYS],
    }
    pq.write_table(pa.table(frame), folder / "BA.d.parquet")
    with bars.writing(path) as round_:
        round_.daily(
            BA, [_fresh(d, str(100 + n)) for n, d in enumerate(DAYS) if n >= len(DAYS) - 5]
        )
    said = headstart_days.main(folder, path, [BA], ONE)
    assert f"BA: {len(DAYS) - 6} days filled from {DAYS[0]}" in said
    assert bars.sources(path, BA, bars.DAILY) == {
        Source.ARCHIVE: 5,
        Source.TREND_DAILY: len(DAYS) - 6,
    }
    assert ": 0 days filled" in (headstart_days.main(folder, path, [BA], ONE))


def test_stooq_raws_daily_zip_enters_under_its_source_and_a_hole_is_left(tmp_path: Path) -> None:
    folder, path = tmp_path / "raw", tmp_path / "market.db"
    (folder / "2026-10-24").mkdir(parents=True)
    head = "<TICKER>,<PER>,<DATE>,<TIME>,<OPEN>,<HIGH>,<LOW>,<CLOSE>,<VOL>,<OPENINT>"
    rows = [
        f"BA.US,D,{d:%Y%m%d},000000,{n + 99},{n + 101},{n + 98},{n + 100},9,0"
        for n, d in enumerate(DAYS)
    ]
    rows[3] = f"BA.US,D,{DAYS[3]:%Y%m%d},000000,,,,,,0"  # a hole: that day has no bar
    with zipfile.ZipFile(folder / "2026-10-24/d_us_txt__24oct26.zip", "w") as made:
        made.writestr("data/daily/us/nyse stocks/1/ba.us.txt", "\n".join([head, *rows]))
    with bars.writing(path) as round_:
        round_.daily(
            BA, [_fresh(d, str(100 + n)) for n, d in enumerate(DAYS) if n >= len(DAYS) - 5]
        )
    said = headstart_days.main(folder, path, [BA], ONE)
    assert f"BA: {len(DAYS) - 6} days filled from {DAYS[0]}" in said
    assert bars.sources(path, BA, bars.DAILY)[Source.STOOQ_RAW] == len(DAYS) - 6
    assert ": 0 days filled" in (headstart_days.main(folder, path, [BA], ONE))


def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """The quality job's broker and archive refuse; its disk check never reads this PC's drive."""
    refused = Refused("none")
    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: lambda _l, _d: refused)
    monkeypatch.setattr(backfill, "_archive", lambda _l, _d: refused)
    monkeypatch.setattr(history, "recent", lambda _now, _home: lambda _l, _s: refused)
    monkeypatch.setattr(archive, "five_pull", lambda _now: lambda _l, _s: refused)
    monkeypatch.setattr(shutil, "disk_usage", lambda _p: SimpleNamespace(total=100, free=50))


def test_the_nightly_gaps_entry_fills_a_broker_missing_london_day_from_local_stooq_in_pounds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _no_network(monkeypatch)
    iitu, vhyg = (next(x for x in LINES if x.symbol == s) for s in ("IITU", "VHYG"))
    for polled in ("POLLED_LINES", "LINES"):  # the job itself, over the two lines asked about
        monkeypatch.setattr(quality, polled, (iitu, vhyg))
    days, hole = venues.sessions("LSE", date(2026, 11, 2), date(2026, 11, 16)), date(2026, 11, 12)
    with bars.writing(tmp_path / bars.LIVE, Source.IBKR) as held:
        for line in (iitu, vhyg):  # VHYG has no Stooq file: named, and IITU still filled
            held.days(line, [_fresh(d, "35.44") for d in days if d != hole])
    file = tmp_path / "stooq/freq=d/market=uk/ticker=IITU.UK/part.parquet"
    file.parent.mkdir(parents=True)
    pence = dict.fromkeys(("open", "high", "low", "close"), [3544.0] * len(days))
    at = {"ts": [datetime(d.year, d.month, d.day) for d in days], "volume": [9] * len(days)}
    pq.write_table(pa.table({**at, **pence, "row_state": ["OK"] * len(days)}), file)
    register = tmp_path / "data_register.md"
    register.write_text(f"| IMPORT | `{tmp_path / 'stooq'}` |\n", encoding="utf-8")
    code = headstart_days.gaps(tmp_path, register, datetime(2026, 11, 17, tzinfo=UTC))
    said = capsys.readouterr().out
    filled = {b.day: b for b in bars.daily(tmp_path / bars.LIVE, iitu)}[hole]
    assert filled.close == Decimal("35.44")  # Stooq's 3544 pence, in the pounds held
    assert bars.sources(tmp_path / bars.LIVE, iitu, bars.DAILY)[Source.STOOQ_DAILY] == 1
    assert said.startswith("quality: RED, 1 bars backfilled,") and said.count("\n") == 1
    assert "VHYG: 1 sessions missing, the first 2026-11-12" in said and "unfilled 1" in said
    assert code == 1  # the quality job's own line and exit code: red, VHYG's hole named


def test_the_head_starts_ask_held_and_go_line_by_line_through_one_door(tmp_path: Path) -> None:
    path, at = tmp_path / "market.db", datetime(2026, 10, 20, 15, tzinfo=UTC)
    with bars.writing(path) as round_:
        round_.daily(BA, [_fresh(date(2026, 10, 20), "100")])
    assert not headstart_days.held(path, BA, "1h", Source.STOOQ_HOURLY)  # no hour held yet
    one = Five(at, *(Decimal(100),) * 4, 9)
    assert headstart_hours.enter(BA, (one,), path, "1h", Source.STOOQ_HOURLY).startswith("BA: 1 ")
    assert headstart_days.held(path, BA, "1h", Source.STOOQ_HOURLY)
    assert not hasattr(headstart_hours, "held") and not hasattr(headstart_hours, "main")


def test_the_research_lists_old_rows_are_replaced_so_many_a_run_and_the_next_run_goes_on(
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    spy = next(line for line in LINES if line.symbol == "SPY")
    names = ("AAA", "BBB", "CCC", "DDD", "EEE")
    research = [Line(n, "US", "USD", 1) for n in names]
    day = date(2011, 2, 1)
    with bars.writing(path, Source.DATABASE) as old:
        for line in (*research, spy):
            old.days(line, [Bar(day, Decimal(10), Decimal(11), Decimal(9), Decimal(10), 5)])
    asked: list[str] = []

    def whole(line: Line) -> Refused | list[Bar]:
        asked.append(line.symbol)
        if line.symbol == "BBB":
            return Refused("the archive was busy")
        return [Bar(day, Decimal(12), Decimal(13), Decimal(11), Decimal(12), 5)]

    lines = [research[0], research[1], spy, *research[2:]]
    first = headstart_days.research(path, lines, whole, 2)
    assert asked == ["AAA", "BBB"] and first[0] == ["AAA: 1 days"]
    assert "BBB: the archive was refused" in first[1][0]
    second = headstart_days.research(path, lines, whole, 2)
    assert asked == ["AAA", "BBB", "CCC", "DDD"] and second == (["CCC: 1 days", "DDD: 1 days"], [])
    headstart_days.research(path, lines, whole, 2)
    assert headstart_days.research(path, lines, whole, 2) == ([], [])
    assert asked == ["AAA", "BBB", "CCC", "DDD", "EEE"], "a refused line is not asked again"
    assert all(source is Source.ARCHIVE for source in bars.by_day(path, research[0]).values())
    assert bars.by_day(path, spy)[day] is Source.DATABASE, "a traded line is left alone"


def test_the_funds_the_ladder_judges_have_their_old_rows_replaced_before_the_rest_of_the_research_list(  # noqa: E501 - the check is named by the card
) -> None:
    from lab import universe

    ranked = [line for line in headstart_days.order() if line not in LINES]
    judged = [line for line in universe.BROADS if line not in LINES]
    assert {line.symbol for line in judged} >= {"EWU", "DBC"}
    assert ranked[: len(judged)] == judged, [line.symbol for line in ranked[: len(judged)]]
    assert len(ranked) == len(set(ranked)), "each line is asked once"


def _flat(day: date, close: str) -> Bar:
    c = Decimal(close)
    return Bar(day, c, c + 1, c - 1, c, 5)


def test_the_old_row_replacer_counts_lines_left_and_ends_red_only_for_a_half_replaced_line(
    tmp_path: Path,
) -> None:
    first, second = date(2011, 2, 1), date(2011, 2, 2)
    answers = {
        "AAA": [_flat(first, "10.2"), _flat(second, "10.3")],  # wholly replaced
        "BBB": [_flat(second, "10.5")],  # the archive lacks a day, close to the old row
        "CCC": [_flat(second, "14")],  # half replaced, 40 in 100 from the old row beside it
        "DDD": [_flat(first, "10.1"), _flat(second, "10.1")],
    }

    def whole(line: Line) -> Refused | list[Bar]:
        return answers[line.symbol]

    def planted(home: Path, names: tuple[str, ...]) -> tuple[Path, list[Line]]:
        home.mkdir()
        path = home / bars.LIVE
        lines = [Line(n, "US", "USD", 1) for n in names]
        with bars.writing(path, Source.DATABASE) as old:
            for line in lines:
                old.days(line, [_flat(first, "10"), _flat(second, "10")])
        return path, lines

    path, lines = planted(tmp_path / "a", ("AAA", "BBB", "CCC", "DDD"))
    said, code = headstart_days.old_run(path, lines, whole, 3)
    last = said.splitlines()[-1]
    counted = re.search(r"(\d+) lines? still hold old-desk days.*?(\d+) taken this run", last)
    assert counted and counted.groups() == ("1", "3"), last
    assert code == 1 and re.search(r"FAULT\b.*\bCCC\b", said), said
    assert "BBB" in said and not re.search(r"FAULT\b.*\bBBB\b", said), said
    assert bars.by_day(path, lines[0])[first] is Source.ARCHIVE, "which rows are replaced is kept"

    path, lines = planted(tmp_path / "b", ("BBB",))
    said, code = headstart_days.old_run(path, lines, whole, 3)
    assert code == 0 and "BBB" in said and "FAULT" not in said, said
    assert bars.by_day(path, lines[0])[first] is not Source.ARCHIVE, "the lacking day stands"


def test_an_old_row_far_in_time_from_an_archive_row_is_not_half_replaced(tmp_path: Path) -> None:
    path, line = tmp_path / bars.LIVE, Line("AAA", "US", "USD", 1)
    early, late = date(2011, 2, 1), date(2013, 2, 1)
    with bars.writing(path, Source.DATABASE) as old:
        old.days(line, [_flat(early, "10"), _flat(late, "30"), _flat(date(2013, 2, 4), "30")])
    said, code = headstart_days.old_run(path, [line], lambda _: [_flat(late, "30.1")], 1)
    assert bars.by_day(path, line)[late] is Source.ARCHIVE, said
    assert code == 0 and "FAULT" not in said, said  # doubled in two years: no fault


def test_old_rows_whose_opens_its_adjusted_twin_disagrees_with_are_replaced_first(
    tmp_path: Path,
) -> None:
    path, day = tmp_path / bars.LIVE, date(2011, 2, 1)
    plain, opened = Line("AAA", "US", "USD", 1), Line("BBB", "US", "USD", 1)
    ten, nine, eleven = Decimal(10), Decimal(9), Decimal(11)
    with bars.writing(path, Source.DATABASE) as old:
        old.days(plain, [_flat(day, "10")])
        old.days(opened, [Bar(day, nine, eleven, nine, ten, 5)])  # opens a tenth under its close
    with bars.writing(path, Source.ARCHIVE) as archive:  # both twins open at their close
        for line in (plain, opened):
            archive.days(replace(line, symbol=line.symbol + TAG), [_flat(day, "10")])
    whole = lambda _: [_flat(day, "10")]  # noqa: E731 - the archive's answer for either
    assert headstart_days.research(path, [plain, opened], whole, 1) == (["BBB: 1 days"], [])
    assert bars.by_day(path, plain)[day] is Source.DATABASE, "the plain line waits its turn"
