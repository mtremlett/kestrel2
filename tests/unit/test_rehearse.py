"""The rehearsal: a planted stretch of a day lived through the desk's own step."""

from __future__ import annotations

import importlib
import importlib.util
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import book, day, gateway, halt, paper, rehearse
from desk.bars_parts import StoreWait
from desk.gateway import Known, State
from desk.orders import Charges


def test_a_rehearsed_hour_lives_every_five_minutes_through_the_desks_own_step_and_names_each_fault(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert importlib.util.find_spec("desk.rehearse"), "the desk has no rehearsal of its own step"
    rehearse = importlib.import_module("desk.rehearse")
    monkeypatch.setattr(paper, "dial", Mock(side_effect=paper.NotPaper("account 'U1' is live")))
    desk, _post = _desk(tmp_path)
    start = MON.replace(hour=9, minute=0, second=0, microsecond=0)
    lived = rehearse.lived(desk, start, start + timedelta(hours=1))
    assert lived.steps == 12  # every five minutes, none skipped after a fault
    assert lived.faults[0][0] == start and len(lived.faults) == lived.steps
    assert all("NotPaper" in why for _at, why in lived.faults)
    assert lived.sent == () and lived.counted is False


def test_a_rehearsal_says_what_the_desk_told_him_and_what_its_book_holds_after_the_stretch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(paper, "dial", Mock(side_effect=paper.NotPaper("account 'U1' is live")))
    desk, post = _desk(tmp_path)
    start = MON.replace(hour=9, minute=0, second=0, microsecond=0)
    lived = rehearse.lived(desk, start, start + timedelta(hours=1))
    assert lived.told == tuple(call.args[0] for call in post.call_args_list)
    morning, failed, idle = lived.told
    assert "NOT ready" in morning and "NotPaper: account 'U1' is live" in failed
    assert "not trading" in idle
    assert lived.booked == {}


def test_a_rehearsal_says_which_halts_stand_when_the_stretch_ends(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """RB-903: each scene says what the desk booked, stopped and told."""
    monkeypatch.setattr(paper, "dial", Mock(side_effect=paper.NotPaper("account 'U1' is live")))
    desk, _post = _desk(tmp_path)
    start = MON.replace(hour=9, minute=0, second=0, microsecond=0)
    assert rehearse.lived(desk, start, start + timedelta(minutes=5)).stopped == ()
    halt.call(desk.root, start, "a planted halt")
    lived = rehearse.lived(desk, start, start + timedelta(minutes=10))
    assert lived.stopped == ("a planted halt",)


def test_a_rehearsed_day_that_does_not_count_says_why_as_24_december_would_have(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """24 Dec 2026: a halt called at 07:15 and lifted at 08:46, after the open, lost the day."""
    monkeypatch.setattr(paper, "dial", Mock(side_effect=paper.NotPaper("account 'U1' is live")))
    desk, _post = _desk(tmp_path)
    called = datetime(2026, 12, 24, 7, 15, tzinfo=UTC)
    start, zero = called.replace(hour=9, minute=0), Decimal(0)

    def lived(*halted: datetime) -> rehearse.Lived:
        costs = Charges(*[zero] * 5)
        kept = day.Record(date(2026, 12, 24), zero, costs, zero, (), zero, 0, halted, 0)
        book._write(desk.root / day.RECORDS, [day.HEADER, day._row(kept)])
        return rehearse.lived(desk, start, start + timedelta(minutes=5))

    unkept = rehearse.lived(desk, start, start + timedelta(minutes=5))
    assert unkept.counted is False and "no record" in unkept.uncounted
    good = lived()
    assert good.counted is True and good.uncounted == ""
    stood = halt.call(desk.root, called, "no New York bar was heard", by="pre-flight", his=False)
    halt.lift(desk.root, stood, called.replace(hour=8, minute=46), "heard", "pre-flight")
    lost = lived(called)
    assert lost.counted is False and lost.stopped == ()
    assert "a halt was in force" in lost.uncounted
    assert "called 07:15 UTC: no New York bar was heard" in lost.uncounted


def test_a_rehearsal_counts_the_rounds_lost_while_the_price_store_is_locked_and_the_market_open(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """RB-563: on 22 Dec 2026 a history fill held the price store for fifteen minutes."""
    never = Known(State.UNWELL, "a pretend gateway, never ready")
    monkeypatch.setattr(gateway, "known", Mock(return_value=never))
    for hour, open_ in ((9, True), (17, True), (5, False)):  # London, New York alone, all shut
        start = MON.replace(hour=hour, minute=0, second=0, microsecond=0)
        desk, _post = _desk(tmp_path / str(hour))
        locked = tuple(start + n * timedelta(minutes=5) for n in range(3))
        wait = StoreWait("the price store is held by another: database is locked")
        held = Mock(side_effect=[wait] * 3 + [desk.held(start.date())] * 99)
        got = rehearse.lived(replace(desk, held=held), start, start + timedelta(minutes=30))
        assert got.steps == 6 and tuple(at for at, _why in got.faults) == locked
        assert got.lost == (locked if open_ else ())
