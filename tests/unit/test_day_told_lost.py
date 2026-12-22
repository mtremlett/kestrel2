"""RB-572: a day that did not count tells him its cause that evening, and the count by cause since
1 December, from the desk's own records."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import _desk

from desk import book, day, day_money, day_parts, day_told, halt, messenger, running
from desk.gateway import Known, State
from desk.orders import Charges

NONE, COSTS = Decimal(0), Charges(*[Decimal(0)] * 5)
NVDA, THREE = ("NVDA", "VUSA"), ("MSTR", "NVDA", "VHYG")
CALLED = datetime(2026, 12, 14, 7, 15, 20, 519748, tzinfo=UTC)
WHY = (
    "the pre-flight is NO-GO: the last deep run: ValueError: RED: SIMCITY DIED, 2026-12-13 23:00 "
    "UTC: PermissionError: [WinError 5] Access is denied: " + "'worlds, blocked' " * 20
)
EVENING = datetime(2026, 12, 14, 21, 6, tzinfo=UTC)
READY = Known(State.READY, "ready")


def _day(on: int, differ: tuple[str, ...] = (), halted: bool = False, stopped: int | None = 0):  # type: ignore[no-untyped-def]
    called = (CALLED,) if halted else ()
    profit = None if differ else NONE
    return day.Record(date(2026, 12, on), profit, COSTS, NONE, differ, NONE, 0, called, stopped)


#: December as the desk's records.csv has it, to Monday 14
LOST = [
    _day(4),
    _day(7, ("VHYG",)),
    *(_day(n, THREE) for n in (8, 9, 10)),
    _day(11),
    _day(14, halted=True),
]


def _root(home: Path, kept: list[day.Record]) -> Path:
    book._write(home / day.RECORDS, [day.HEADER, *map(day._row, kept)])
    halt.stop(home, Mock(cancel=lambda: ()), CALLED, WHY, by="the pre-flight")
    return home


def test_the_14th_names_the_halts_own_reason_and_the_count_by_cause(tmp_path: Path) -> None:
    told = day_told.lost(_root(tmp_path, LOST), LOST[-1])
    why, tally = told.splitlines()
    assert why.startswith(
        "❌ Why Mon 14 Dec did not count: a halt was in force, called 07:15 UTC: "
        "the pre-flight is NO-GO: the last deep run: ValueError: RED: SIMCITY DIED"
    )
    assert len(why) < 300, "a halt's long words are cut, his message stays short"
    assert tally == (
        "📊 Lost since 1 Dec: 5 of 7 days: 4 the book was not the broker's "
        "(VHYG 4, MSTR 3, NVDA 3); 1 a halt was in force"
    )


def test_each_clause_is_named_and_a_day_is_counted_once_under_its_first(tmp_path: Path) -> None:
    both = _day(15, NVDA, halted=True, stopped=5)
    root = _root(tmp_path, [both, _day(16, stopped=None), _day(17, stopped=3)])
    said = day_told.lost(root, both)
    assert "the book was not the broker's on NVDA, VUSA; a halt was in force" in said
    assert "5 of its orders were stopped by a halt or the kill switch" in said
    assert "no order was sent" in day_told.lost(root, _day(16, stopped=None))
    tally = said.splitlines()[1]
    assert tally.startswith("📊 Lost since 1 Dec: 3 of 3 days: 1 the book was not the broker's")
    assert "; 1 no order was sent; 1 its orders were stopped" in tally and "in force" not in tally


def test_a_day_withheld_for_a_missing_price_is_never_called_a_broker_difference(
    tmp_path: Path,
) -> None:
    """The profit is withheld too for a close or a rate owed, the book being the broker's."""
    owed = ("VUSA" + day_money.NO_CLOSE_OWED, "NVDA e1.01" + day_money.NO_RATE_OWED)
    only, both = _day(15, owed), _day(16, ("NVDA", owed[0]))
    root = _root(tmp_path, [only, both, _day(17, ("VUSA" + day_money.LEFT_LINES,))])
    said, tally = day_told.lost(root, only).splitlines()
    assert "the broker's" not in said and f"its profit could not be worked out ({owed[0]}" in said
    assert "the book was not the broker's on NVDA; its profit" in day_told.lost(root, both)
    assert tally == (
        "📊 Lost since 1 Dec: 3 of 3 days: 1 the book was not the broker's (NVDA 1); "
        "2 its profit could not be worked out"
    )


def test_two_halts_of_one_moment_each_tell_their_reason_and_an_older_ones_day(
    tmp_path: Path,
) -> None:
    root, broker = _root(tmp_path, LOST), Mock(cancel=lambda: ())
    halt.stop(root, broker, CALLED, "a second fall\nin New York", by="watch")
    twice = day.Record(CALLED.date(), NONE, COSTS, NONE, (), NONE, 0, (CALLED, CALLED), 0)
    said = day_told.lost(root, twice)
    assert "the pre-flight is NO-GO" in said and "a second fall in New York" in said
    after = day.Record(date(2026, 12, 15), NONE, COSTS, NONE, (), NONE, 0, (CALLED,), 0)
    assert "called Mon 14 Dec 07:15 UTC" in day_told.lost(root, after)


def test_a_halt_with_no_reason_kept_is_said_so_never_left_out(tmp_path: Path) -> None:
    book._write(tmp_path / day.RECORDS, [day.HEADER, day._row(LOST[-1])])
    assert "called 07:15 UTC: its reason is not on the halts' record" in day_told.lost(
        tmp_path, LOST[-1]
    )


def test_a_day_that_counts_says_no_cause(tmp_path: Path) -> None:
    assert day_told.lost(_root(tmp_path, LOST[:1]), LOST[0]) == ""


def test_the_evening_message_carries_the_last_lost_days_cause(tmp_path: Path) -> None:
    told = messenger.evening(_root(tmp_path, LOST), EVENING, READY, Mock(return_value=1))
    assert told and "❌ Why Mon 14 Dec did not count" in told.text and "📊 Lost since" in told.text


def test_a_day_recorded_after_the_evening_message_tells_its_cause_the_same_evening_once(
    tmp_path: Path,
) -> None:
    """21 Dec: the evening message went at 21:06, the record was made at 21:49."""
    root, post = _root(tmp_path, LOST[:-1]), Mock(side_effect=range(1, 9))
    messenger.evening(root, EVENING, READY, post)
    assert messenger.lost(root, EVENING, post) is None, "the day has no record yet"
    book._write(root / day.RECORDS, [day.HEADER, *map(day._row, LOST)])
    late = EVENING + timedelta(minutes=43)
    told = messenger.lost(root, late, post)
    assert told and told.name == "lost 2026-12-14" and "SIMCITY DIED" in told.text
    assert messenger.lost(root, late, post) == told and post.call_count == 2, "told twice"


def test_a_day_that_counts_or_was_already_told_or_is_past_his_bedtime_sends_nothing(
    tmp_path: Path,
) -> None:
    post, late = Mock(side_effect=range(1, 9)), EVENING + timedelta(minutes=43)
    good = _root(tmp_path / "good", LOST[:-1])  # the evening message goes, then the day counts
    messenger.evening(good, EVENING, READY, post)
    book._write(good / day.RECORDS, [day.HEADER, *map(day._row, [*LOST[:-1], _day(14)])])
    assert messenger.lost(good, late, post) is None, "a day that counts was called lost"
    told = _root(tmp_path / "told", LOST)  # its record was made before the evening message
    messenger.evening(told, EVENING, READY, post)
    assert messenger.lost(told, late, post) is None
    root = _root(tmp_path / "late", LOST[:-1])  # owed: told by neither message yet
    messenger.evening(root, EVENING, READY, post)
    book._write(root / day.RECORDS, [day.HEADER, *map(day._row, LOST)])
    assert messenger.lost(root, EVENING.replace(hour=22, minute=0), post) is None, "he is asleep"
    assert messenger.lost(root, EVENING.replace(hour=20), post) is None, "before the evening's"
    assert messenger.lost(root, late, post), "nothing was owed: the two refusals prove nothing"


@pytest.mark.parametrize("clause", list(day_parts.Clause))
def test_each_clause_failed_alone_has_a_cause_of_its_own(
    tmp_path: Path, clause: day_parts.Clause
) -> None:
    alone = {
        day_parts.Clause.BOOK: _day(15, NVDA),
        day_parts.Clause.HALT: _day(15, halted=True),
        day_parts.Clause.SENT: _day(15, stopped=None),
        day_parts.Clause.UNSTOPPED: _day(15, stopped=1),
    }[clause]
    assert set(day_parts.Clause) - alone.clauses == {clause}
    said = day_told.lost(_root(tmp_path, [alone]), alone)
    assert "did not count: " in said and day_told.UNNAMED not in said


def test_a_lost_day_of_a_cause_the_desk_has_no_words_for_says_so_and_costs_no_message(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    odd = _day(14)
    object.__setattr__(odd, "counts", False)  # as a clause added later would leave it
    monkeypatch.setattr(day, "records", lambda _root: (odd,))
    monkeypatch.setattr(day_told, "records", lambda _root: (odd,))
    told = messenger.evening(_root(tmp_path, []), EVENING, READY, Mock(return_value=1))
    assert told and f"Why Mon 14 Dec did not count: {day_told.UNNAMED}\n" in told.text
    assert f"1 of 1 days: 1 {day_told.UNNAMED}" in told.text


def test_the_evening_message_never_calls_a_missing_price_a_broker_difference(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path, [_day(14, ("VUSA" + day_money.NO_CLOSE_OWED,))])
    told = messenger.evening(root, EVENING, READY, Mock(return_value=1))
    assert told and "broker" not in told.text and "No profit published" in told.text
    both = _root(tmp_path / "both", [_day(14, ("NVDA", "VUSA" + day_money.NO_CLOSE_OWED))])
    told = messenger.evening(both, EVENING, READY, Mock(return_value=1))
    line = "No profit published: book differs from broker on NVDA; VUSA: no close owed\n"
    assert told and line in told.text


def test_the_desks_own_step_sends_the_lost_days_message(tmp_path: Path) -> None:
    desk, post = _desk(_root(tmp_path, LOST[:-1]))
    running._say(desk, EVENING, READY)
    book._write(desk.root / day.RECORDS, [day.HEADER, *map(day._row, LOST)])
    running._say(desk, EVENING + timedelta(minutes=43), READY)
    told = [c.args[0] for c in post.call_args_list if "❌ Why Mon 14 Dec" in c.args[0]]
    assert len(told) == 1, "a lost day's cause was not told by the step that recorded it"
