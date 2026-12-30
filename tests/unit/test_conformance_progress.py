"""Conformance always progresses (his Thu 3 Dec): one line's fault ends that run as a named
finding and the next run draws again; the switch is pulled only when the account may not be as
found; each market's clean runs in a row are the goal's number, said in his hourly message."""

from __future__ import annotations

import csv
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_conformance import (
    EQQQ,
    FX,
    HOME,
    LAST,
    MON,
    SPY,
    STAMP,
    _market,
    _run,
    _run_soak,
    _seen,
    _world,
)

from desk import book, command, conformance, gateway, keeper, placing, pnl
from desk import conformance_tape as tape
from desk.broker import Pretend, Report
from desk.lines import Line
from desk.orders import Order, Sale
from desk.store import Bar

US = datetime(2026, 11, 16, 15, 25, tzinfo=UTC)  #: a Monday: London and New York both open
CLEAN = "CONFORMANCE us: 6 of 6 steps done on AAPL, each recorded beside the pretend broker's in x."
FAULT = (
    "CONFORMANCE us: 5 of 6 steps done on MSTR, each recorded beside the pretend broker's in x. "
    "FAILED: a market buy at the open, its stop resting. A later day tries again; the account "
    "left as found. Its fault: FAILED, Unprotected: MSTR: these do not agree."
)


def _first_buy_then(broker: Pretend, fault: Exception, sends: bool = True) -> None:
    """The first run's first buy (conf1) goes to the broker, or not, and its place fails so."""
    place, planted = broker.place, [fault]

    def placed(order: Order | Sale) -> Report:
        if "-conf1" not in order.order_id or not planted:
            return place(order)
        if sends:
            place(order)
        raise planted.pop()

    broker.place = placed  # type: ignore[method-assign]


def _ledger(root: Path) -> list[list[str]]:
    with (root / conformance.ROOT / tape.LEDGER).open(encoding="utf-8") as kept:
        return list(csv.reader(kept))[1:]


def test_a_line_found_protected_after_unprotected_leaves_the_switch_off_and_the_next_run_sends(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broker = _world(monkeypatch)
    words = "the broker's last word of it was Filled ... these do not agree"
    _first_buy_then(broker, placing.Unprotected(words))
    assert _run_soak(tmp_path, MON, "london") == 1
    assert book.killed(tmp_path / conformance.ROOT) is None, "one line's fault pulled the switch"
    said = _ledger(tmp_path)[-1][2]
    assert f"Its fault: FAILED, Unprotected: {words}" in said and "left as found" in said
    assert tape.streaks(tmp_path / conformance.ROOT)["london"].clean == 0
    assert _run_soak(tmp_path, MON + timedelta(hours=1), "london") == 0  #: drawn again, and done
    assert any("conf1lse1105" in sent for sent in broker.submitted())
    kept = tape.streaks(tmp_path / conformance.ROOT)["london"]
    assert kept.clean == 1 and kept.fault is not None and words in kept.fault[1]


def test_a_place_failed_unknown_an_order_the_broker_may_hold_still_pulls_the_switch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broker = _world(monkeypatch)
    _first_buy_then(broker, ConnectionError("the gateway says 326"), sends=False)
    assert _run_soak(tmp_path, MON, "london") == 1
    assert "kill switch is on" in (book.killed(tmp_path / conformance.ROOT) or "")
    assert _run_soak(tmp_path, MON + timedelta(hours=1), "london") == 1
    assert "NOT BEGUN" in _ledger(tmp_path)[-1][2]
    assert tape.streaks(tmp_path / conformance.ROOT)["london"].clean == 0


def test_a_run_that_stops_on_an_error_is_a_row_of_the_ledger_never_silence(tmp_path: Path) -> None:
    def broke(*_: object) -> tuple[bool, str]:
        raise ValueError("the broker lists no plain line of the market for the run to trade")

    with pytest.raises(ValueError, match="no plain line"):
        tape.soak(tmp_path, "us", lambda: US, broke)
    no_line = "US: ValueError: the broker lists no plain line of the market for the run to trade"
    assert tape.streaks(tmp_path)["us"].fault == (US, no_line)


def _plant(root: Path, rows: list[tuple[datetime, str, str]]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    with (root / tape.LEDGER).open("w", newline="", encoding="utf-8") as kept:
        csv.writer(kept).writerows([tape.HEAD, *((at.isoformat(), m, a) for at, m, a in rows)])


def test_the_streak_counts_clean_runs_in_a_row_and_resets_on_a_fault(tmp_path: Path) -> None:
    minute = timedelta(minutes=1)
    idle = "CONFORMANCE us: nothing done, a desk round runs 08:00-08:30 and 14:30-15:00."
    barred = "CONFORMANCE us NOT BEGUN, nothing sent: the kill switch is on"
    _plant(tmp_path, [(US, "us", CLEAN), (US + minute, "us", FAULT)])
    assert tape.streaks(tmp_path)["us"].clean == 0
    rows = [(US, "us", CLEAN), (US + minute, "us", FAULT), (US + 2 * minute, "us", barred)]
    rows += [(US + n * minute, "us", CLEAN if n % 2 else idle) for n in range(3, 10)]
    _plant(tmp_path, [*rows, (US + 10 * minute, "london", FAULT.replace("us:", "london:"))])
    kept = tape.streaks(tmp_path)
    assert kept["us"].clean == 4, "an idle round is neither clean nor a fault"
    assert kept["us"].fault == (US + 2 * minute, "US: the kill switch is on")
    assert kept["london"].clean == 0 and kept["us"].begun == US + 9 * minute
    said = tape.told(tmp_path, US + 10 * minute)
    assert said.startswith("\nConformance: UK 0, US 4 clean in a row; last fault 15:35 UK, ")
    assert "MSTR: FAILED, Unprotected: MSTR: these do not agree" in said


def test_a_market_open_with_no_run_begun_for_two_rounds_is_said_as_a_fault(tmp_path: Path) -> None:
    before = US - timedelta(days=3)  #: Friday's runs: Monday's are owed from their own hour
    _plant(tmp_path, [(before, "us", CLEAN), (before, "london", CLEAN.replace("us:", "london:"))])
    late = tape.told(tmp_path, US.replace(minute=30))
    assert "🚨 Conformance FAULT: no UK run begun for 360 minutes while its market is open" in late
    assert "no US run begun for 30 minutes" in late
    assert "no US run" not in tape.told(tmp_path, US.replace(minute=29))
    assert "FAULT" not in tape.told(tmp_path, US.replace(hour=14, minute=50)), "a desk round"
    assert "FAULT" not in tape.told(tmp_path, US.replace(hour=22)), "both markets shut"
    _plant(tmp_path, [])
    morning = US.replace(hour=9, minute=59)  #: London's run is owed from 09:30 UK
    assert "no UK run" not in tape.told(tmp_path, morning)
    assert "no UK run begun for 30 minutes" in tape.told(tmp_path, morning + timedelta(minutes=1))


def test_his_hourly_message_says_the_streak_while_the_gateway_is_up(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _plant(tmp_path / conformance.ROOT, [(US, "us", CLEAN)])
    post = Mock(return_value=1)
    monkeypatch.setattr(pnl, "told", Mock(return_value="the day so far"))
    ready = gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", Mock(return_value=ready))
    desk = command._desk(tmp_path / command.ROOT, post, tmp_path)
    desk = replace(desk, held=lambda _day: ({}, set()), rates=lambda _day: FX)
    command.hourly(desk, US + timedelta(minutes=5))
    assert "\nConformance: UK 0, US 1 clean in a row" in post.call_args.args[0]


def test_london_runs_on_a_us_holiday_the_refusal_sends_nothing_so_no_calendar_gates_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    thanksgiving = datetime(2026, 11, 26, 10, 5, tzinfo=UTC)  # New York shut, London in session
    day = date(2026, 11, 25)

    def saved(
        _home: Path, _day: date, lines: list[Line]
    ) -> tuple[dict[Line, tuple[Bar, ...]], set[str]]:
        return {
            x: (Bar(day, *(Decimal(LAST[x.symbol][0]),) * 4, LAST[x.symbol][1]),) for x in lines
        }, set()

    monkeypatch.setattr(keeper, "saved", saved)
    broker = _market(conformance.plan([EQQQ], SPY, thanksgiving.date(), FX, STAMP, HOME), EQQQ)
    monkeypatch.setattr(placing, "Paper", lambda _list, _root, _clock, door: _seen(door) or broker)
    monkeypatch.setattr(
        conformance,
        "_raised",
        lambda *_: lambda _o: broker.open(thanksgiving.date() + timedelta(1)),
    )
    assert _run(tmp_path, thanksgiving, "london") == 0
    assert "9 of 9 steps done on EQQQ" in capsys.readouterr().out


def test_a_failed_step_whose_last_step_had_nothing_to_put_back_says_the_account_is_as_found(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch, late=True)
    assert _run(tmp_path, MON, "london") == 1
    said = capsys.readouterr().out
    assert "FAILED: the stop triggered. A later day tries again; the account left as found." in said
    assert "NOT AS FOUND" not in said


def test_a_fault_of_an_earlier_day_is_told_with_its_day(tmp_path: Path) -> None:
    """21 Dec's 17:14 fault read as today's on 28 Dec."""
    _plant(tmp_path, [(US, "us", FAULT)])
    assert "; last fault Mon 16 Nov 15:25 UK, " in tape.told(tmp_path, US + timedelta(days=7))
