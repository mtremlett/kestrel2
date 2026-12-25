"""The repair of a spliced stretch of a line's daily bars: read again from one source."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, store_repair
from desk.bars import Source
from desk.lines import Line
from desk.store import Bar

EWU = Line("EWU", "US", "USD", 1)
#: ten weekdays from Monday 21 February 2005, the week EWU's old rows begin
DAYS = [d for d in (date(2005, 2, 21) + timedelta(n) for n in range(14)) if d.weekday() < 5]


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
