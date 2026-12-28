"""The rehearsal's half-hour cases, apart from its whole day so each file runs in seconds."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pytest
import test_placing as tp
from rehearsal_world import fast_store, let_go  # noqa: F401 - closes the held stores
from rehearsal_world import world as _world
from test_command import MON, SUNDAY, _run, _stall
from test_paper import Said
from test_reports import END
from test_running import MADE

from desk import book, command, keeper, running, running_notes
from desk.intraday import ZOO_RULES


def test_the_rehearsal_names_each_failed_step_fill_and_leftover_and_rehearses_the_zoo_switch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(command, "EVERY", timedelta(minutes=30))  #: half-hour steps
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
    # a failed step is named, the next carries on: one bad read is GO saying so, all bad is not
    bad: dict[bytes, Said] = {tp.FILLS: [("99", "1")]}
    code, line = rehearse(1, _800=bad, _830={tp.FILLS: [END]})
    assert code == 0 and "34 steps at the paper Gateway (1 failed and the next" in line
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
    zoos: list[tuple[bool, bool]] = []  #: each step's zoo switch, and the soak's rules on it
    monkeypatch.setattr(
        running, "step", lambda d, _: zoos.append((d.zoo, set(ZOO_RULES) <= set(d.rules)))
    )
    (tmp_path / "desk" / running.ZOO_ON).touch()
    (tmp_path / "desk" / running_notes.SOAK_ON).touch()  #: the soak's own switch is rehearsed too
    rehearse(5)
    assert zoos and all(zoo and soak for zoo, soak in zoos)
    (tmp_path / "desk" / running.ZOO_ON).unlink()
    zoos.clear()
    rehearse(6)
    assert zoos and not any(zoo for zoo, _ in zoos)  #: off by default: no file, no zoo (CANON B6)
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


def test_a_stalled_account_read_ends_no_go_naming_the_read_and_the_step_tally(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    monkeypatch.setattr(command, "EVERY", timedelta(minutes=30))  #: half-hour steps, 34 a day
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
    assert "34 of 34 steps passed" in line


def test_the_rehearsal_may_begin_on_a_weekday_once_the_markets_are_shut_and_far_from_the_next_open(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    answers.update({tp.FILLS: [END], tp.ACCOUNT: tp.EMPTY})
    monkeypatch.setattr(command, "EVERY", timedelta(minutes=30))  #: half-hour steps, 34 a day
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
