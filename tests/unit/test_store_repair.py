"""The repair of a spliced stretch of a line's daily bars: read again from one source."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Sequence
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import archive, bars, store_repair
from desk.bars import Source
from desk.bars_form import entered
from desk.lines import POLLED_LINES, POUND, Line, held
from desk.store import Bar

EWU = Line("EWU", "US", "USD", 1)
#: ten weekdays from Monday 21 February 2005, the week EWU's old rows begin
DAYS = [d for d in (date(2005, 2, 21) + timedelta(n) for n in range(14)) if d.weekday() < 5]


def planted(
    store: Path, line: Line, rows: Sequence[Bar], source: Source = Source.STOOQ_DAILY
) -> None:
    """Rows held from before the entry check, put straight into the history store."""
    with bars.writing(store, source) as round_:
        round_.days(line, [])
    key = (line.venue, line.symbol, bars.DAILY)
    with closing(sqlite3.connect(bars.files(store)[bars.DAILY])) as raw, raw:
        put = [(*key, b.day.toordinal(), *entered(b), source.value) for b in rows]
        raw.executemany("INSERT INTO bar VALUES (?,?,?,?,?,?,?,?,?,?)", put)


def _bar(day: date, close: str) -> Bar:
    price = Decimal(close)
    return Bar(day, price, price, price, price, 1000)


def test_a_spliced_stretch_is_read_again_from_one_source_keeping_each_old_row(
    tmp_path: Path,
) -> None:
    """EWU's case of 24 Dec: the old desk's dividend-adjusted rows (20) beside the broker's
    traded ones (30), one stray broker row inside them. Repaired from the broker, every day of
    the stretch is the broker's or named unavailable, each replaced row is kept first, none is
    deleted, the old and new close of each changed day are told, and a second run changes
    nothing."""
    store = tmp_path / "bars.db"
    with bars.writing(store, Source.IBKR) as round_:  # the stray row and the true rows after
        round_.daily(EWU, [_bar(DAYS[2], "30.20"), *(_bar(d, "31.00") for d in DAYS[6:])])
    with bars.writing(store, Source.STOOQ_DAILY) as round_:  # the old store's adjusted rows
        round_.days(EWU, [_bar(d, "20.00") for d in DAYS[:6]])
    answered = [_bar(d, f"30.{n}0") for n, d in enumerate(DAYS[:5])]  # none for DAYS[5]
    with pytest.raises(ValueError, match="EWU.*outside"):
        store_repair.repair(store, EWU, DAYS[0], DAYS[5], [*answered, _bar(DAYS[6], "31.00")])
    done = store_repair.repair(store, EWU, DAYS[0], DAYS[5], answered, Source.IBKR)
    assert done.changed == tuple(
        (d, Decimal("20.0000"), Decimal(f"30.{n}000")) for n, d in enumerate(DAYS[:5]) if n != 2
    )
    assert done.unavailable == (DAYS[5],)  # no answer for it: named, never read as the old basis
    shown = {b.day: b.close for b in bars.daily(store, EWU)}
    assert DAYS[5] not in shown and [shown[d] for d in DAYS[:5]] == [b.close for b in answered]
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as raw:
        assert raw.execute("SELECT count(*) FROM bar").fetchone() == (10,)  # no row deleted
        sources = raw.execute(
            "SELECT DISTINCT source FROM bar WHERE at < ?", (DAYS[5].toordinal(),)
        ).fetchall()
        assert sources == [("IBKR paper",)]
        kept = raw.execute("SELECT at, close, source FROM correction ORDER BY at").fetchall()
    old = Source.STOOQ_DAILY.value
    assert kept == [(d.toordinal(), "20.0000", old) for n, d in enumerate(DAYS[:5]) if n != 2]
    again = store_repair.repair(store, EWU, DAYS[0], DAYS[5], answered, Source.IBKR)
    assert (again.changed, again.unavailable) == ((), (DAYS[5],))
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as raw:
        assert raw.execute("SELECT count(*) FROM correction").fetchone() == (4,)


def test_a_repair_the_writer_will_not_let_in_lands_nothing_and_names_its_days(
    tmp_path: Path,
) -> None:
    """The archive never takes a day the broker holds: a repair from it over the broker's day is
    refused by the line's name, and the old row beside it is left read as it was."""
    store = tmp_path / "bars.db"
    with bars.writing(store, Source.IBKR) as round_:
        round_.daily(EWU, [_bar(DAYS[1], "30.10")])
    with bars.writing(store, Source.STOOQ_DAILY) as round_:
        round_.days(EWU, [_bar(DAYS[0], "20.00")])
    answers = [_bar(DAYS[0], "30.00"), _bar(DAYS[1], "30.50")]
    with pytest.raises(ValueError, match=f"EWU.*{DAYS[1]}.*refused"):
        store_repair.repair(store, EWU, DAYS[0], DAYS[1], answers, Source.ARCHIVE)
    assert [b.close for b in bars.daily(store, EWU)] == [Decimal("20.0000"), Decimal("30.1000")]


def test_a_trial_repair_tells_each_change_and_writes_nothing_and_a_silent_source_withdraws_nothing(
    tmp_path: Path,
) -> None:
    """A trial says what the repair would do and leaves the store as it was; a source that
    answers too few of the held days is refused by the line's name, so nothing is withdrawn."""
    store = tmp_path / "bars.db"
    with bars.writing(store, Source.STOOQ_DAILY) as round_:
        round_.days(EWU, [_bar(d, "20.00") for d in DAYS])
    answered = [_bar(d, "30.00") for d in DAYS[:9]]
    tried = store_repair.repair(store, EWU, DAYS[0], DAYS[9], answered, Source.IBKR, dry=True)
    assert tried.changed == tuple((d, Decimal("20.0000"), Decimal("30.0000")) for d in DAYS[:9])
    assert tried.unavailable == (DAYS[9],)
    assert [b.close for b in bars.daily(store, EWU)] == [Decimal("20.0000")] * 10
    with pytest.raises(ValueError, match="EWU.*unanswered"):
        store_repair.repair(store, EWU, DAYS[0], DAYS[9], answered[:2], Source.IBKR)
    assert [b.close for b in bars.daily(store, EWU)] == [Decimal("20.0000")] * 10


def test_the_repair_command_shows_a_stretch_first_and_writes_only_when_told(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """SGLN's case of 25 Dec: three closes in dollars among pound ones. The plain run prints each
    day it would change with both closes and writes nothing; told WRITE, no move over 25% is
    read back; an unknown line and an empty answer fail and change nothing."""
    sgln = next(line for line in POLLED_LINES if line.symbol == "SGLN")
    days = [d for d in (date(2011, 5, 9) + timedelta(n) for n in range(14)) if d.weekday() < 5]
    store = tmp_path / "bars.db"
    old = ["16.40" if 2 <= n < 5 else "10.00" for n in range(len(days))]
    with bars.writing(store, Source.STOOQ_DAILY) as round_:
        round_.days(sgln, [_bar(d, c) for d, c in zip(days, old, strict=True)])
    asked: list[str] = []

    def ask(line: Line, first: date, last: date) -> Sequence[Bar]:
        asked.append(line.symbol)
        return [_bar(d, "10.00") for d in days if first <= d <= last]

    def silent(_line: Line, _first: date, _last: date) -> Sequence[Bar]:
        return []

    def closes() -> list[Decimal]:
        return [b.close for b in bars.daily(store, sgln)]

    held = closes()
    span = [str(days[0]), str(days[-1])]
    assert store_repair.main(store, ["ZZZZ", *span], ask) == 1 and asked == []
    assert store_repair.main(store, ["SGLN", *span], silent) == 1 and closes() == held
    assert store_repair.main(store, ["SGLN", *span], ask) == 0 and closes() == held
    rows = capsys.readouterr().out.splitlines()
    for day in days[2:5]:
        assert any(str(day) in row and "16.4" in row and "10.0" in row for row in rows)
    assert store_repair.main(store, ["SGLN", *span, "WRITE"], ask) == 0
    after = closes()
    assert all(abs(b / a - 1) <= Decimal("0.25") for a, b in zip(after, after[1:], strict=False))
    assert after == [Decimal("10.0000")] * len(days)


def test_each_stretch_where_the_old_stores_rows_sit_among_traded_rows_is_found_and_a_clean_join_is_not(  # noqa: E501 - the check is named by the card
    tmp_path: Path,
) -> None:
    """QYLD's old rows (about 12) alternate with the archive's (about 25); EWU's old rows end
    beside the broker's a third higher; VLUE's join with no gap. Two stretches, none for VLUE."""
    qyld, vlue = (Line(s, "US", "USD", 1) for s in ("QYLD", "VLUE"))
    store = tmp_path / "bars.db"
    with bars.writing(store, Source.IBKR) as round_:
        round_.daily(EWU, [_bar(d, "31.00") for d in DAYS[6:]])
        round_.daily(vlue, [_bar(d, "30.10") for d in DAYS[6:]])
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.days(qyld, [_bar(d, "25.00") for d in (*DAYS[1:8:2], *DAYS[8:])])
    with bars.writing(store, Source.STOOQ_DAILY) as round_:
        round_.days(qyld, [_bar(d, "12.00") for d in DAYS[0:7:2]])
        round_.days(EWU, [_bar(d, "20.00") for d in DAYS[:6]])
        round_.days(vlue, [_bar(d, "30.00") for d in DAYS[:6]])
    assert store_repair.spliced(store, qyld) == ((DAYS[0], DAYS[6]),)
    assert store_repair.spliced(store, EWU) == ((DAYS[0], DAYS[5]),)
    assert store_repair.spliced(store, vlue) == ()


def test_a_pound_line_day_held_in_dollars_is_turned_into_pounds_at_its_rate(
    tmp_path: Path,
) -> None:
    """SGLN, 2011: six days the broker lacks hold the close times the pound's rate; each is
    turned into pounds at its day's stored rate, never refused as unanswered."""
    sgln = Line("SGLN", "LSE", "GBP", 1)
    days = [d for d in (date(2011, 4, 4) + timedelta(n) for n in range(14)) if d.weekday() < 5]
    store = tmp_path / "bars.db"
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.days(POUND, [_bar(d, "1.6000") for d in days])
    with bars.writing(store, Source.STOOQ_DAILY) as round_:
        round_.days(sgln, [_bar(d, "16.00") for d in days[2:8]])
    answered = [_bar(d, "10.00") for d in days[:2] + days[8:]]
    done = store_repair.repair(store, sgln, days[0], days[-1], answered, Source.IBKR)
    assert done.unavailable == ()
    shown = {b.day: b.close for b in bars.daily(store, sgln)}
    assert all(shown[d] == Decimal("10.0000") for d in days[2:8])


def test_a_pound_lines_day_that_moves_by_the_days_pound_rate_is_named_a_dollar_day(
    tmp_path: Path,
) -> None:
    """IITU, 24 Nov 2015: a pound fund's close falls by the day's pound rate, 1.51, a day kept in
    dollars. Only that day is named: not a pound fund's real fall of a fifth, nor a dollar fund's
    fall of the same size as the first."""
    days = [d for d in (date(2015, 11, 16) + timedelta(n) for n in range(14)) if d.weekday() < 5]
    dollars, fifth = Line("IITU", "LSE", "GBP", 1), Line("IUSU", "LSE", "GBP", 1)
    usd = Line("QQQ", "US", "USD", 1)
    store = tmp_path / "bars.db"
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.days(POUND, [_bar(d, "1.5100") for d in days])
    planted(store, dollars, [_bar(d, "5.0330" if n < 4 else "3.3331") for n, d in enumerate(days)])
    planted(store, fifth, [_bar(d, "5.00" if n < 4 else "4.00") for n, d in enumerate(days)])
    planted(store, usd, [_bar(d, "5.0330" if n < 4 else "3.3331") for n, d in enumerate(days)])
    assert store_repair.dollar_days(store, dollars) == (days[4],)
    assert store_repair.dollar_days(store, fifth) == ()
    assert store_repair.dollar_days(store, usd) == ()


def test_every_pound_line_in_the_store_is_scanned_for_dollar_days_and_only_those_are_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """RB-919: IITU, ICDU and IESU opened kept in dollars and no one named them till a person
    typed the line; one scan over every held daily line names each pound line's dollar days."""
    days = [d for d in (date(2015, 11, 16) + timedelta(n) for n in range(14)) if d.weekday() < 5]
    dollars, fifth = Line("IITU", "LSE", "GBP", 1), Line("IUSU", "LSE", "GBP", 1)
    usd = Line("QQQ", "US", "USD", 1)
    store = tmp_path / "bars.db"
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.days(POUND, [_bar(d, "1.5100") for d in days])
    planted(store, dollars, [_bar(d, "5.0330" if n < 4 else "3.3331") for n, d in enumerate(days)])
    planted(store, fifth, [_bar(d, "5.00" if n < 4 else "4.00") for n, d in enumerate(days)])
    planted(store, usd, [_bar(d, "5.0330" if n < 4 else "3.3331") for n, d in enumerate(days)])
    assert store_repair.dollar_lines(store) == {("LSE", "IITU"): (days[4],)}
    assert store_repair.main(store, ["SCAN"], lambda *_: []) == 0
    assert capsys.readouterr().out == f"DOLLAR DAYS LSE IITU: {days[4]}\n"


def test_the_whole_store_scan_names_a_dollar_stretch_and_not_a_market_move_by_the_pound_rate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """RB-919: on 28 Dec the scan named 220 lines, nearly all real market days (24 Mar 2020, Sep
    2022) and geared funds. IITU opens in dollars and falls back by the pound's 1.51 on its fifth
    day; IUSU slips into dollars for three days and back: both named. VUAG's rally by the rate that
    stays, ICDU's crash by the rate three weeks after its first day, and 3TSL's same three-day slip
    (a geared fund) are not."""
    days = [d for d in (date(2015, 11, 16) + timedelta(n) for n in range(30)) if d.weekday() < 5]
    store = tmp_path / "bars.db"
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.days(POUND, [_bar(d, "1.5100") for d in days])
    shapes: dict[str, Callable[[int], str]] = {
        "IITU": lambda n: "5.0330" if n < 4 else "3.3331",
        "IUSU": lambda n: "6.04" if 3 <= n <= 5 else "4.00",
        "VUAG": lambda n: "4.00" if n < 10 else "6.04",
        "ICDU": lambda n: "5.0330" if n < 15 else "3.3331",
        "3TSL": lambda n: "6.04" if 3 <= n <= 5 else "4.00",
    }
    for symbol, shape in shapes.items():
        planted(store, held("LSE", symbol), [_bar(d, shape(n)) for n, d in enumerate(days)])
    assert set(store_repair.dollar_lines(store)) == {("LSE", "IITU"), ("LSE", "IUSU")}
    assert store_repair.main(store, ["SCAN"], lambda *_: []) == 0
    told = sorted(line.split(":")[0] for line in capsys.readouterr().out.splitlines())
    assert told == ["DOLLAR DAYS LSE IITU", "DOLLAR DAYS LSE IUSU"]


def test_a_pound_lines_stretch_kept_in_dollars_is_named_from_its_first_dollar_day_to_its_last(
    tmp_path: Path,
) -> None:
    """IITU opens 20 Nov 2015 in dollars and falls by the pound's 1.51 on 24 Nov: its first four
    days are the dollar days, not the 24th. IUSU slips into dollars for three days and back: those
    three. A pound fund's fall of a fifth and a dollar fund's fall of the pound's rate give none."""
    days = [d for d in (date(2015, 11, 16) + timedelta(n) for n in range(14)) if d.weekday() < 5]
    opens, slips = Line("IITU", "LSE", "GBP", 1), Line("IUSU", "LSE", "GBP", 1)
    fifth, usd = Line("IESU", "LSE", "GBP", 1), Line("QQQ", "US", "USD", 1)
    store = tmp_path / "bars.db"
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.days(POUND, [_bar(d, "1.5100") for d in days])
    planted(store, opens, [_bar(d, "5.0330" if n < 4 else "3.3331") for n, d in enumerate(days)])
    planted(store, slips, [_bar(d, "6.04" if 3 <= n <= 5 else "4.00") for n, d in enumerate(days)])
    planted(store, fifth, [_bar(d, "5.00" if n < 4 else "4.00") for n, d in enumerate(days)])
    planted(store, usd, [_bar(d, "5.0330" if n < 4 else "3.3331") for n, d in enumerate(days)])
    assert store_repair.dollar_stretches(store, opens) == ((days[0], days[3]),)
    assert store_repair.dollar_stretches(store, slips) == ((days[3], days[5]),)
    assert store_repair.dollar_stretches(store, fifth) == ()
    assert store_repair.dollar_stretches(store, usd) == ()


def test_a_line_held_only_in_the_history_store_is_repaired_by_the_command(tmp_path: Path) -> None:
    """RB-748: EWU is held, not polled; the command reads its stretch again from the broker."""
    ewu = Line("EWU", "US", "USD", 1)
    assert "EWU" not in {line.symbol for line in POLLED_LINES}
    days = [date(2005, 2, d) for d in (21, 22, 23, 24, 25, 28)]
    store = tmp_path / "bars.db"
    with bars.writing(store, Source.STOOQ_DAILY) as round_:
        round_.days(ewu, [_bar(d, "20") for d in days])
    asked: list[Line] = []

    def ask(line: Line, first: date, last: date) -> Sequence[Bar]:
        asked.append(line)
        return [_bar(d, "30") for d in days if first <= d <= last]

    span = [str(days[0]), str(days[-1])]
    assert store_repair.main(store, ["QQZZ", *span], ask) == 1 and asked == []
    assert store_repair.main(store, ["EWU", *span, "WRITE"], ask) == 0
    assert asked == [ewu]
    assert [b.close for b in bars.daily(store, ewu)] == [Decimal("30.0000")] * len(days)


def test_a_brokers_day_in_another_unit_is_put_back_from_the_archive_and_a_sound_one_is_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-854, NVDA's 16 November 1999: told ARCHIVE, the command puts back that day alone."""
    store = tmp_path / "bars.db"
    closes = ["20.00", "20.10", "20.20", "20.30", "20.40"]
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.days(EWU, [_bar(DAYS[n], closes[n]) for n in (0, 1, 3, 4)])
    with bars.writing(store, Source.IBKR) as round_:  # a sound broker's day among them
        round_.daily(EWU, [_bar(DAYS[3], "20.31")])
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as raw:  # one from before the check
        key = (EWU.venue, EWU.symbol, "daily", DAYS[2].toordinal())
        row = (*key, *("100.00",) * 4, 1000, Source.IBKR.value)
        raw.execute("INSERT INTO bar VALUES (?,?,?,?,?,?,?,?,?,?)", row)
        raw.commit()

    def ask(_line: Line, first: date, last: date) -> Sequence[Bar]:
        days = zip(DAYS, closes, strict=False)
        return [_bar(d, c) for d, c in days if first <= d <= last]

    span = ["EWU", str(DAYS[0]), str(DAYS[4]), "ARCHIVE"]

    def free(line: Line, day: date, *_: object, **__: object) -> tuple[Bar, ...]:
        return tuple(ask(line, DAYS[0], day))

    monkeypatch.setattr(archive, "fetch", free)
    before = {b.day: b.close for b in bars.daily(store, EWU)}
    assert store_repair.main(store, span, ask) == 0
    assert {b.day: b.close for b in bars.daily(store, EWU)} == before
    for _ in range(2):  # a second run changes nothing
        assert store_repair.main(store, [*span, "WRITE"], ask) == 0
        after = {b.day: b.close for b in bars.daily(store, EWU)}
        assert after == {**before, DAYS[2]: Decimal("20.2000")}
        with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as raw:
            asked = "SELECT close FROM correction WHERE at = ?"
            assert raw.execute(asked, (DAYS[2].toordinal(),)).fetchall() == [("100.00",)]
