"""The keeper's roll: the live day's bars of every span copied unchanged into the long database,
each with its source."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import bars, collector, keeper, keeper_live, weather
from desk.bars import Five, Source
from desk.history_write import keeper as planted
from desk.lines import LINES, Line
from desk.spans import Timed
from desk.store import Bar


def test_a_roll_leaves_the_long_database_holding_the_live_bars_with_their_sources(
    tmp_path: Path,
) -> None:
    hot, now, price = tmp_path / keeper.HOT, datetime(2026, 11, 16, 10, tzinfo=UTC), Decimal(5)
    line = Line("BBB", "LSE", "GBP", 1)
    with bars.writing(hot, Source.IBKR) as kept:
        kept.timed(line, "1m", (Timed("1m", now, price, price, price, price, 1),))
        kept.five(line, (Five(now, price, price, price, price, 1),))
        for span in ("15m", "30m"):  # every span the live store holds, none listed
            kept.timed(line, span, (Timed(span, now, price, price, price, price, 1),))
    assert keeper.main(tmp_path, now, ["--roll"]) == 0
    assert keeper.main(tmp_path, now, ["--roll"]) == 0  # again: the same bars, not more
    found = []
    for file in (hot, bars.files(hot)[bars.DAILY]):
        with closing(sqlite3.connect(file)) as held:
            found.append(held.execute("SELECT * FROM bar ORDER BY span").fetchall())
    assert found[0] == found[1] and len(found[0]) == 4 and found[0][0][-1] == Source.IBKR.value


def test_a_round_writes_the_hour_the_five_minute_bars_complete_and_no_partial_span(
    tmp_path: Path,
) -> None:
    hot, open_, price = tmp_path / keeper.HOT, datetime(2026, 11, 16, 8, tzinfo=UTC), Decimal(5)
    line = Line("BBB", "LSE", "GBP", 1)
    minutes = [open_ + timedelta(minutes=5 * n) for n in range(16)]  # 08:00-09:15: one whole hour
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(line, [Five(at, price, price, price, price, 1) for at in minutes])
    keeper.rolled(hot, [line], minutes[-1] + timedelta(minutes=5))
    for span, count, source in (
        ("15m", 5, Source.ROLLUP_5M),
        ("30m", 2, Source.ROLLUP_5M),
        ("1h", 1, Source.ROLLUP_30M),
        ("4h", 0, None),
    ):
        got = bars.timed(hot, line, span, open_, open_ + timedelta(hours=3))
        assert len(got) == count
        assert not count or set(bars.sources(hot, line, span)) == {source}
    assert keeper.rolled(hot, [line], minutes[-1] + timedelta(minutes=5)) == []  # nothing differs
    late, other = open_ + timedelta(hours=5), price + 1  # a held hour the fives do not make
    with bars.writing(hot, Source.IBKR) as kept:
        kept.timed(line, "1h", (Timed("1h", late, other, other, other, other, 1),))
        kept.five(line, [Five(late + timedelta(minutes=5 * n), price, price, price, price, 1)
                         for n in range(12)])  # fmt: skip
    told = keeper.rolled(hot, [line], late + timedelta(hours=2))
    assert any(t.startswith("FAULT BBB 1h") for t in told)
    assert keeper.rolled(hot, [line], late + timedelta(hours=2)) == []  # said once, not every round
    assert (tmp_path / keeper.CLASHES_SAID).read_text("utf-8").startswith("FAULT BBB 1h")
    keeper.rolled(hot, [line], late + timedelta(days=60))  # past the roll-up's reach: forgotten
    assert (tmp_path / keeper.CLASHES_SAID).read_text("utf-8") == ""


def test_a_round_leaves_each_rolled_span_as_fresh_as_its_base(tmp_path: Path) -> None:
    hot, open_, price = tmp_path / keeper.HOT, datetime(2026, 11, 16, 8, tzinfo=UTC), Decimal(5)
    line, ends = Line("BBB", "LSE", "GBP", 1), open_ + timedelta(hours=2)
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(line, [Five(open_ + timedelta(minutes=5 * n), price, price, price, price, 1)
                         for n in range(24)])  # fmt: skip
    keeper.rolled(hot, [line], ends)
    for span, length in (("15m", 15), ("30m", 30), ("1h", 60)):
        got = bars.timed(hot, line, span, open_, ends)
        assert got[-1].start + timedelta(minutes=length) == ends  # the base's last bar is in it


def test_a_roll_from_a_moment_copies_only_from_it_and_the_nightly_roll_everything(
    tmp_path: Path,
) -> None:
    """Every round copied the whole live store (2.5 million rows on 27 Nov) and the keeper ran out
    of its 240 seconds 10 times in 27: a roll given a moment copies from it, `--roll` the rest."""
    hot, now, price = tmp_path / keeper.HOT, datetime(2026, 11, 16, 10, tzinfo=UTC), Decimal(5)
    line, old = Line("BBB", "LSE", "GBP", 1), now - keeper_live.RECENT - timedelta(minutes=15)
    with bars.writing(hot, Source.IBKR) as kept:
        kept.timed(
            line, "15m", (Timed("15m", at, price, price, price, price, 1) for at in (old, now))
        )
    long = bars.files(hot)[bars.DAILY]
    keeper_live.roll(hot, now - keeper_live.RECENT)
    assert [b.start for b in bars.timed(long, line, "15m", old, now + timedelta(1))] == [now]
    assert keeper.main(tmp_path, now, ["--roll"]) == 0  # the nightly job: nothing older is lost
    assert [b.start for b in bars.timed(long, line, "15m", old, now + timedelta(1))] == [old, now]


def test_a_roll_writes_only_what_the_long_database_lacks_and_waits_for_no_writer(
    tmp_path: Path,
) -> None:
    """The greenkeeper writes the long database all day (O205): a roll that rewrote the week each
    round starved it and was starved ('no end after 240 seconds', 'database is locked'). A week
    already held is read, never written: the roll ends while another holds the write lock."""
    hot, now, price = tmp_path / keeper.HOT, datetime(2026, 11, 16, 10, tzinfo=UTC), Decimal(5)
    line = Line("BBB", "LSE", "GBP", 1)
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(line, (Five(now, price, price, price, price, 1),))
    long = bars.files(hot)[bars.DAILY]
    assert keeper_live.roll(hot).startswith("roll: 1 bars")
    with closing(sqlite3.connect(long, timeout=0)) as greenkeeper:
        greenkeeper.execute("BEGIN IMMEDIATE")  # a greenkeeper write in flight
        assert keeper_live.roll(hot).startswith("roll: 0 bars")
        greenkeeper.rollback()
    with bars.writing(hot, Source.IBKR) as kept:  # a held moment restated: it is written again
        kept.five(line, (Five(now, price, price, price, price, 2),))
    assert keeper_live.roll(hot).startswith("roll: 1 bars")
    assert bars.five(long, line, now, now + timedelta(1))[0].volume == 2


def test_a_roll_reaches_the_hot_week_by_its_key_never_scanning_the_whole_hot_table(
    tmp_path: Path,
) -> None:
    """17 rounds ended 'no end after 240 seconds' on 4 Dec: the planner scanned all 12.5 million
    hot bars for each roll, whatever its `since` (65 s cold); each held line is searched by key."""
    hot = tmp_path / keeper.HOT
    with bars.writing(hot, Source.IBKR):
        pass
    with closing(sqlite3.connect(bars.files(hot)[bars.DAILY])) as dst:
        dst.executescript(";".join(bars.SCHEMA))
        dst.execute("ATTACH DATABASE ? AS hot", (str(hot),))
        plan = [row[3] for row in dst.execute("EXPLAIN QUERY PLAN " + keeper_live.NEW, (0,))]
    assert not [step for step in plan if step.startswith("SCAN b")], plan


def test_a_writer_refused_beside_a_roll_is_told_the_long_file_and_the_rolls_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Red record: 'holder unknown' at headstart 15 and keeper 14. The roll leaves its note on the
    long database, the refusal names that file, and a round clears only its own note."""
    hot, now, price = tmp_path / keeper.HOT, datetime(2026, 11, 16, 10, tzinfo=UTC), Decimal(5)
    line, long = Line("BBB", "LSE", "GBP", 1), bars.files(tmp_path / keeper.HOT)[bars.DAILY]
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(line, (Five(now, price, price, price, price, 1),))
    told: list[str] = []
    unmoved = keeper_live._unmoved

    def beside(dst: sqlite3.Connection, due: list[Any]) -> set[tuple[Any, ...]]:
        monkeypatch.setattr(bars, "WAIT", 0.05)
        with pytest.raises(bars.NoRound) as refused, bars.writing(hot, Source.IBKR) as kept:
            kept.timed(line, "1h", (Timed("1h", now, price, price, price, price, 1),))
        told.append(str(refused.value))
        return unmoved(dst, due)

    monkeypatch.setattr(keeper_live, "_unmoved", beside)
    keeper_live.roll(hot)
    assert str(long) in told[0] and "source roll" in told[0] and "unknown" not in told[0]
    assert not long.with_name(long.name + ".holder").exists()  # the roll cleared its own note


def test_a_writer_on_the_long_database_begins_its_round_while_the_roll_still_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Red record 12 Dec 13:54, 14:48, 15:34: the roll read twice under the lock, 4.9 s each, past
    the 5 s a writer waits. It reads before the lock; a day changed meanwhile waits for the next."""
    hot, now, price = tmp_path / keeper.HOT, datetime(2026, 11, 16, 10, tzinfo=UTC), Decimal(5)
    line, long = Line("BBB", "LSE", "GBP", 1), bars.files(tmp_path / keeper.HOT)[bars.DAILY]
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(line, (Five(now, price, price, price, price, 1),))
    found = keeper_live._found

    def reading(dst: sqlite3.Connection, start: int) -> tuple[list[Any], list[Any], list[Any]]:
        read = found(dst, start)
        monkeypatch.setattr(bars, "WAIT", 0.05)
        with bars.writing(hot, Source.IBKR) as kept:  # a round begins: no refusal, the roll reads
            kept.five(line, (Five(now, price, price, price, price, 2),))
            kept.timed(line, "1h", (Timed("1h", now, price, price, price, price, 1),))
        return read

    monkeypatch.setattr(keeper_live, "_found", reading)
    assert keeper_live.roll(hot).startswith("roll: 0 bars")  # its day moved: left to the next roll
    monkeypatch.setattr(keeper_live, "_found", found)
    assert keeper_live.roll(hot).startswith("roll: 1 bars")
    assert bars.five(long, line, now, now + timedelta(1))[0].volume == 2


def test_a_roll_from_mid_day_still_copies_the_bars_of_the_day_it_begins_in(tmp_path: Path) -> None:
    """A day begun before since is read, never marked rolled: its bars after since are copied."""
    hot, price = tmp_path / keeper.HOT, Decimal(5)
    line, since = Line("BBB", "LSE", "GBP", 1), datetime(2026, 11, 16, 6, tzinfo=UTC)
    with bars.writing(hot, Source.IBKR) as kept:
        kept.timed(
            line, "15m", (Timed("15m", since + timedelta(hours=2), price, price, price, price, 1),)
        )
    assert keeper_live.roll(hot, since).startswith("roll: 1 bars")


def test_the_nightly_roll_records_the_days_market_weather(tmp_path: Path) -> None:
    """RB-753: the weather command was finished and run by nothing; the nightly roll runs it."""
    rows = [{"date": "2024-02-23", "value": "4.1"}]

    def fred(_: str) -> bytes:
        return json.dumps({"observations": rows}).encode()

    stamp = datetime(2024, 2, 23, 22, tzinfo=UTC)
    assert collector.run(tmp_path, {"FRED_API_KEY": "k"}, stamp, fred) == 0
    keep = planted(tmp_path / bars.LIVE, {"SPY": 1})
    days = [date(2025, 1, 6) + timedelta(n + 2 * (n // 5)) for n in range(70)]  # weekdays only
    spy = next(line for line in LINES if line.symbol == "SPY")
    closes = [Decimal(100 + n % 9) for n in range(len(days))]
    keep(spy, "1d", tuple(Bar(d, c, c, c, c, 1) for d, c in zip(days, closes, strict=True)))
    assert keeper.main(tmp_path, datetime(2025, 4, 18, 22, tzinfo=UTC), ["--roll"]) == 0
    market = tmp_path / weather.FOLDER / "market.jsonl"
    assert market.is_file(), "the nightly roll recorded no market weather"
    assert len(market.read_text("utf-8").splitlines()) == len(days) - weather.TREND_DAYS + 1


def test_a_failed_weather_step_fails_the_roll_and_an_unheld_index_is_said(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The roll says no weather recorded when the index is unheld, and exits 1 when it fails."""
    now = datetime(2025, 4, 18, 22, tzinfo=UTC)
    keep = planted(tmp_path / bars.LIVE, {"SPY": 1, "QQQ": 1})
    one = (Bar(date(2025, 4, 17), Decimal(1), Decimal(1), Decimal(1), Decimal(1), 1),)
    keep(next(line for line in LINES if line.symbol == "QQQ"), "1d", one)
    assert keeper.main(tmp_path, now, ["--roll"]) == 0
    assert "no SPY daily bars held" in capsys.readouterr().out
    spy = next(line for line in LINES if line.symbol == "SPY")
    keep(spy, "1d", one)
    (tmp_path / weather.FOLDER).mkdir()
    (tmp_path / weather.FOLDER / "market.jsonl").write_text("{not json\n", "utf-8")
    assert keeper.main(tmp_path, now, ["--roll"]) == 1
    assert "MISSED: weather: the command failed" in capsys.readouterr().err
