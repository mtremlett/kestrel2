"""The rehearsal of a whole day with the markets shut, in a file of its own."""

from __future__ import annotations

import inspect
from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
import test_command
import test_placing as tp
from test_command import FRI, MON, SUNDAY, _run, _world
from test_paper import Said, _account, _but, _order
from test_reports import BOUGHT, CENT, END, LISTED
from test_running import MADE, fast_store

from desk import (
    book,
    command,
    day,
    keeper,
    listing,
    paper,
    placing,
    running,
    running_notes,
)
from desk.lines import TRADED, Line
from desk.listing import Listing, Unlisted


def test_the_rehearsal_lives_the_last_session_again_on_its_own_record_with_no_market_trading(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers, whole, script = _world(monkeypatch), running.step, dict[int, dict[bytes, Said]]()
    fast_store(tmp_path / keeper.HOT, 51)

    def step(desk: running_notes.Desk, now: datetime) -> None:
        answers.update(script.get(now.hour * 100 + now.minute, {}))
        whole(desk, now)

    def rehearse(at: int, **changes: dict[bytes, Said]) -> tuple[int, str]:
        answers.update({tp.FILLS: [END], tp.ACCOUNT: tp.EMPTY})
        script.clear()
        script.update({int(moment[1:]): change for moment, change in changes.items()})
        return _run(tmp_path, SUNDAY + timedelta(seconds=at), "--rehearse"), capsys.readouterr().out

    monkeypatch.setattr(running, "step", step)
    assert rehearse(0) == (
        0,
        "REHEARSAL GO: Fri 13 Nov lived again in 199 steps at the paper Gateway (0 failed and "
        "the next carried on), no market trading: 0 orders decided, 0 of them sent to the broker "
        "and cancelled, none filled; the account left as found, the day's record made, 5 messages "
        "written and none sent to his phone. NO ORDER REACHED THE BROKER: this rehearsal does not "
        "prove the sending.\n",
    )
    (scratch,) = (tmp_path / "desk" / "rehearsals").iterdir()
    assert [record.day for record in day.records(scratch)] == [FRI]
    assert [note.what for note in running_notes.notes(scratch)] == ["orders LSE", "orders US"]
    assert [path.name for path in (tmp_path / "desk").iterdir()] == ["rehearsals"]
    # a failed step is named, the next carries on: one bad read is GO saying so, all bad is not
    bad: dict[bytes, Said] = {tp.FILLS: [("99", "1")]}
    code, line = rehearse(1, _800=bad, _805={tp.FILLS: [END]})
    assert code == 0 and "199 steps at the paper Gateway (1 failed and the next" in line
    code, line = rehearse(2, _800=bad)
    assert code == 1 and "the day's record was not made; steps that failed: 08:00 UTC Val" in line
    # a fill, and shares on the account at its end: each is NO-GO in its own words
    code, line = rehearse(3, _1200={tp.FILLS: [MADE, END], tp.ACCOUNT: tp.BARE})
    assert code == 1 and line.startswith("REHEARSAL NO-GO: New York's round of orders was not")
    for said in ("FILLED, the markets shut: ['20261113-bollinger", "account is not as found"):
        assert said in line
    assert "The paper account differs from the desk's book on IITU: those lines are parked" in line
    # orders of the desk's own still working at its end are cancelled, and named: NO-GO
    code, line = rehearse(4, _2200={tp.ACCOUNT: tp.WORKING, tp.CANCELS: tp.GONE})
    assert code == 1 and "not as found; left working, now cancelled: ('a', 'f')" in line
    # the desk's zoo switch is rehearsed too: on in the desk, on at every rehearsed step
    zoos: list[bool] = []
    monkeypatch.setattr(running, "step", lambda desk, _now: zoos.append(desk.zoo))
    (tmp_path / "desk" / running.ZOO_ON).touch()
    rehearse(5)
    assert zoos and all(zoos)
    (tmp_path / "desk" / running.ZOO_ON).unlink()
    zoos.clear()
    rehearse(6)
    assert zoos and not any(zoos)  #: off by default: no file, no zoo (CANON B6)
    # not begun: on a day a market trades, or with the desk's own kill switch on; and with
    # the kill switch on
    book.turn(tmp_path / "desk", book.Switch.ON, MON, "his word")
    answers[tp.ACCOUNT] = tp.BARE
    assert _run(tmp_path, MON.replace(hour=13), "--rehearse") == 1
    line = capsys.readouterr().out
    assert line.startswith(
        "REHEARSAL NO-GO: not begun: London and New York trade now, soon or just"
    )
    assert "; the kill switch is on, pulled at 2026-11-16 07:15 UTC: his word." in line


def _stall(patch: pytest.MonkeyPatch, stalls: list[int]) -> tuple[list[int], list[int]]:
    """The account's read times out at the read numbered in `stalls`; the count read so far."""
    reads, whole = [0], paper.whole

    def stall(door: paper.Door | None = None) -> paper.Account:
        reads[0] += 1
        if reads[0] == stalls[0]:
            raise TimeoutError("no answer in 30 s")
        return whole(door)

    patch.setattr(paper, "whole", stall)
    return reads, stalls


def test_a_stalled_account_read_ends_no_go_naming_the_read_and_the_step_tally(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    monkeypatch.setattr(running, "step", lambda *_: None)
    reads, stalls = _stall(monkeypatch, [1])
    assert _run(tmp_path, SUNDAY, "--rehearse") == 1
    assert capsys.readouterr().out == (
        "REHEARSAL NO-GO: the account read before the run stalled: no answer in 30 s.\n"
    )
    reads[0], stalls[0] = 0, 3  #: the cancel reads once between
    assert _run(tmp_path, SUNDAY + timedelta(seconds=1), "--rehearse") == 1
    line = capsys.readouterr().out
    assert "the account read after the run stalled: no answer in 30 s" in line
    assert "199 of 199 steps passed" in line


def test_an_early_stopped_rehearsal_counts_only_the_steps_it_ran(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    ran, _ = [0], _stall(monkeypatch, [3])  #: the account read after the run stalls
    monkeypatch.setattr(running, "step", lambda *_: ran.append(0))
    each = (command.RUN_SECONDS - command.STEP_BOUND) / 8.5
    clock = lambda: SUNDAY + timedelta(seconds=2 + each * (len(ran) - 1))  # noqa: E731
    assert command.main(["--rehearse"], {"KESTREL2_DATA": str(tmp_path)}, clock) == 1
    out = capsys.readouterr().out
    assert "(9 of 199 steps passed, 190 not run)" in out and "; steps that failed: " in out
    assert " UTC stopped, the rehearsal's " in out


def test_a_rehearsal_whose_next_step_would_pass_its_time_stops_and_names_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ticks, steps = iter(range(0, 10_000_000, 600)), list[datetime]()
    monkeypatch.setattr(running, "step", lambda _desk, at: steps.append(at))
    moments = command._moments(FRI)
    desk = command._desk(tmp_path, Mock(), tmp_path)
    clock = lambda: SUNDAY + timedelta(seconds=next(ticks))  # noqa: E731 - ten minutes a call
    failed, stopped, unrun = command._live(desk, moments, clock)
    assert unrun == len(moments) - len(steps)
    spent = f"the rehearsal's {command.RUN_SECONDS} s were spent"
    assert 0 < len(steps) < len(moments) and failed == []
    assert stopped == f"{moments[len(steps)]:%H:%M} UTC stopped, {spent}"


def test_a_rehearsal_of_many_orders_ends_inside_its_time_with_none_working(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A Friday: 313 orders, each its wait and 6 s, three 30 s dials: it ends, none working."""
    moments = command._moments(FRI)
    cost = (313 * (placing.SHUT_SECONDS + 6) + 3 * 30) / len(moments)
    now = [SUNDAY]
    monkeypatch.setattr(running, "step", lambda *_: now.append(now[-1] + timedelta(seconds=cost)))
    desk = command._desk(tmp_path, Mock(), tmp_path)
    assert command._live(desk, moments, lambda: now[-1]) == ([], "", 0)


def test_the_rehearsal_runs_beside_a_held_account_and_leaves_its_holdings_and_stops_as_found(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    whole = running.step
    held = [_but(tp.HELD, 4, name) for name in ("MSTR", "IB1T")]

    def stop(number: str, level: str) -> tuple[Sequence[str], Sequence[str]]:
        return _order(number, f"SELL STP {level}", f"old-{number}-stop", "PreSubmitted")

    both = (stop("7", "171.5"), stop("8", "30.5"))
    account = _account(held, *(part for pair in both for part in pair))
    cases = {  # the account at the rehearsal's end: what it says
        "REHEARSAL GO": account,
        "old-8-stop (AAPL) was cancelled": _account(held, *both[0]),
        "old-8-stop (AAPL) was moved": _account(held, *both[0], *stop("8", "29.5")),
        "shares held, now 0": _account(held[:1], *both[0], *both[1]),
        "its own order a-stop (AAPL) is still working": _account(
            held, *both[0], *both[1], *_order("9", "SELL STP", "a-stop", "PreSubmitted")
        ),
    }
    # Fri 13 Nov: the real desk's buys of the held lines, under the ids the rehearsal decides
    real = [
        _but(
            _but(_but(BOUGHT, 4, n), 14, f"e859.{n}.01.01"), 26, f"20261113-bollinger_pullback-{n}"
        )
        for n in ("IB1T", "MSTR")
    ]
    for said, end in cases.items():
        answers[tp.ACCOUNT], answers[tp.FILLS] = account, [*real, END]

        def step(desk: running_notes.Desk, now: datetime, end: Said = end) -> None:
            whole(desk, now)
            if (now.hour, now.minute) == (22, 0):
                answers[tp.ACCOUNT] = end

        monkeypatch.setattr(running, "step", step)
        code = _run(tmp_path, SUNDAY, "--rehearse")
        out = capsys.readouterr().out
        assert (said in out, code) == (True, int(said != "REHEARSAL GO")), out


def test_the_rehearsal_may_begin_on_a_weekday_once_the_markets_are_shut_and_far_from_the_next_open(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    answers.update({tp.FILLS: [END], tp.ACCOUNT: tp.EMPTY})
    monkeypatch.setattr(running, "step", lambda *_: None)
    for hour, minute, begins in (
        (13, 0, 0),
        (6, 31, 0),
        (8, 0, 0),
        (21, 15, 0),
        (22, 30, 0),
        (23, 30, 0),
        (6, 30, 0),
        (6, 0, 1),
    ):
        _run(tmp_path, MON.replace(hour=hour, minute=minute), "--rehearse")
        assert ("not begun" in capsys.readouterr().out) == (not begins), (hour, minute)


def test_a_rehearsal_step_whose_read_times_out_is_named_and_the_next_step_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stepped = list[datetime]()

    def step(_desk: object, at: datetime) -> None:
        stepped.append(at)
        if len(stepped) == 1:
            raise TimeoutError("timed out")

    monkeypatch.setattr(running, "step", step)
    first = SUNDAY.replace(hour=12)
    failed, stopped, unrun = command._live(
        object(),  # type: ignore[arg-type]
        [first, first + timedelta(minutes=5)],
        lambda: first,
    )
    assert [len(failed), len(stepped), stopped, unrun] == [1, 2, "", 0]
    assert "TimeoutError: timed out" in failed[0]
    monkeypatch.setattr(running, "step", Mock(side_effect=TimeoutError))  # no message: its repr
    failed = command._live(object(), [first], lambda: first)[0]  # type: ignore[arg-type]
    assert failed == [f"{first:%H:%M} UTC TimeoutError: TimeoutError()"]


def test_the_rehearsals_cancel_all_cancels_a_working_order_on_every_line_the_master_trades(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """B1, O217: the rehearsal cancels the desk's working orders on each traded and zoo line."""
    answers = _world(monkeypatch)
    zoox = Line("ZOOX", "LSE", "GBP", 1, isa=True, retail=True)
    monkeypatch.setattr(command, "TRADED", (*TRADED, zoox))

    def read(wanted: Sequence[Line], _door: object = None) -> dict[str, Listing | Unlisted]:
        """The broker lists the working orders' contract as ZOOX's, to whoever asks for ZOOX."""
        zoos: dict[str, Listing | Unlisted] = {
            "ZOOX": Listing(zoox, "212969319", "LSEETF", 100, CENT)
        }
        return zoos if zoox in wanted else {k: v for k, v in LISTED.items() if k != "IITU"}

    monkeypatch.setattr(listing, "read", read)
    monkeypatch.setattr(running, "step", lambda *_: answers.update({tp.ACCOUNT: tp.WORKING}))
    answers.update({tp.CANCELS: tp.GONE})
    assert _run(tmp_path, SUNDAY, "--rehearse") == 1
    assert "left working, now cancelled: ('a', 'f')" in capsys.readouterr().out


def test_a_rehearsal_whose_cancel_is_refused_answers_no_go_naming_the_refused_orders(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """13 Dec: a refused cancel is a NO-GO naming each order refused and each that ended."""
    answers = _world(monkeypatch)

    def refuse(_: object, __: object) -> dict[str, str]:
        raise placing.NotCancelled("still working", ("a",), ("c",))

    monkeypatch.setattr(running, "step", lambda *_: answers.update({tp.ACCOUNT: tp.WORKING}))
    monkeypatch.setattr(placing.Paper, "_cancelled", refuse)
    assert _run(tmp_path, SUNDAY, "--rehearse") == 1
    line = capsys.readouterr().out
    assert "REHEARSAL NO-GO" in line and "cancel refused for ['c']" in line
    assert "left working, now cancelled: ('a'" in line


def test_the_rehearsals_tests_live_in_their_own_file_and_the_preflights_file_has_room() -> None:
    """No rehearsal test is left beside the pre-flight's; its file is well under the cap."""
    left = sorted(
        name for name in vars(test_command) if name.startswith("test_") and "rehears" in name
    )
    assert left == []
    assert len(inspect.getsource(test_command).splitlines()) <= 700
