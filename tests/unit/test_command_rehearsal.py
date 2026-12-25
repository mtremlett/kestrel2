"""The rehearsal of a whole day with the markets shut: its tests, apart from the pre-flight's."""

from __future__ import annotations

import ast
from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
import test_placing as tp
from rehearsal_world import fast_store, let_go  # noqa: F401 - closes the held stores
from rehearsal_world import world as _world
from test_command import FRI, MON, SUNDAY, _run, _stall
from test_paper import Said, _account, _but, _order
from test_reports import BOUGHT, CENT, END, LISTED
from test_running import MADE

from desk import book, command, day, keeper, listing, running, running_notes
from desk.command_parts import Found
from desk.lines import TRADED, Line
from desk.listing import Listing, Unlisted
from desk.paper import Account, Holding, Resting

HERE = Path(__file__).parent
COMMAND = HERE / "test_command.py"
MOVED = (  #: the rehearsal's tests no box names as its check
    "test_the_rehearsal_lives_the_last_session_again_on_its_own_record_with_no_market_trading",
    "test_a_stalled_account_read_ends_no_go_naming_the_read_and_the_step_tally",
    "test_a_rehearsal_whose_next_step_would_pass_its_time_stops_and_names_it",
    "test_the_rehearsal_runs_beside_a_held_account_and_leaves_its_holdings_and_stops_as_found",
    "test_the_rehearsal_may_begin_on_a_weekday_once_the_markets_are_shut_and_far_from_the_next_open",
    "test_the_rehearsals_cancel_all_cancels_a_working_order_on_every_line_the_master_trades",
)
HELD = "test_the_rehearsal_runs_beside_a_held_account_and_leaves_its_holdings_and_stops_as_found"
ENDINGS = ("was cancelled", "was moved", "shares held, now", "is still working")
NAMED = (  #: the rehearsal's tests that ticked boxes name in their check: they stay where named
    "test_a_rehearsal_of_many_orders_ends_inside_its_time_with_none_working",
    "test_an_early_stopped_rehearsal_counts_only_the_steps_it_ran",
    "test_a_rehearsal_step_whose_read_times_out_is_named_and_the_next_step_runs",
    "test_a_rehearsal_whose_cancel_is_refused_answers_no_go_naming_the_refused_orders",
)


def _defined(file: Path) -> set[str]:
    tree = ast.parse(file.read_text(encoding="utf-8"))
    return {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}


def test_the_rehearsals_unnamed_tests_live_in_their_own_file_and_the_preflights_file_has_room() -> (
    None
):  # noqa: E501 - the box's named check
    names, own = _defined(COMMAND), _defined(Path(__file__))
    assert not names & set(MOVED), "left in the pre-flight's file"
    assert set(MOVED) <= own, f"not in the rehearsal's own file: {sorted(set(MOVED) - own)}"
    assert set(NAMED) <= names, "a named check moved"
    lines = len(COMMAND.read_text(encoding="utf-8").splitlines())
    assert lines <= 640, f"the pre-flight's test file is {lines} lines, over 640"


def test_the_rehearsal_lives_the_last_session_again_on_its_own_record_with_no_market_trading(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The one whole day of five-minute steps: one run, and nothing else lives in this test."""
    answers = _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    answers.update({tp.FILLS: [END], tp.ACCOUNT: tp.EMPTY})
    assert (_run(tmp_path, SUNDAY, "--rehearse"), capsys.readouterr().out) == (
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


def test_the_rehearsal_runs_beside_a_held_account_and_leaves_its_holdings_and_stops_as_found(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    monkeypatch.setattr(command, "EVERY", timedelta(minutes=30))  #: half-hour steps, 34 a day
    held = [_but(tp.HELD, 4, name) for name in ("MSTR", "IB1T")]
    stops = [_order("7", "SELL STP 171.5", "old-7-stop", "PreSubmitted")]
    stops += [_order("8", "SELL STP 30.5", "old-8-stop", "PreSubmitted")]
    # Fri 13 Nov: the real desk's buys of the held lines, under the ids the rehearsal decides
    real = [
        _but(
            _but(_but(BOUGHT, 4, n), 14, f"e859.{n}.01.01"), 26, f"20261113-bollinger_pullback-{n}"
        )
        for n in ("IB1T", "MSTR")
    ]
    answers[tp.ACCOUNT] = _account(held, *(part for pair in stops for part in pair))
    answers[tp.FILLS] = [*real, END]
    code = _run(tmp_path, SUNDAY, "--rehearse")
    out = capsys.readouterr().out
    assert (code, "REHEARSAL GO" in out) == (0, True), out


def _rests(number: str, level: str, state: str = "PreSubmitted", ref: str = "") -> Resting:
    return Resting(
        f"id{number}", number, "222", "DU0000001", "AAPL", "SELL", Decimal(10), "STP", "265598",
        ref or f"old-{number}-stop", state, Decimal(10), Decimal(level),
    )  # fmt: skip


def test_each_other_way_the_rehearsal_leaves_a_held_account_is_named_by_its_ending_check() -> None:
    held = (Holding("DU0000001", "MSTR", "STK", "USD", Decimal(4)),)
    stop8, stop9 = _rests("8", "30.5"), _rests("9", "9.5")
    found = Found(frozenset(h.name for h in held), frozenset({"id8", "id9"}))
    ours = _rests("5", "1", ref="a-stop")
    cases = {  # the account at the rehearsal's end: what the ending check says of it
        "old-8-stop (AAPL) was cancelled": Account(held, (stop9,)),
        "old-8-stop (AAPL) was moved": Account(held, (_rests("8", "29.5"), stop9)),
        "MSTR STK USD: 4 shares held, now 0": Account((), (stop8, stop9)),
        "its own order a-stop (AAPL) is still working": Account(held, (stop8, stop9, ours)),
    }
    before = Account(held, (stop8, stop9))
    assert found.changes(before, before) == []
    for said, end in cases.items():
        (words,) = found.changes(before, end)
        assert said in words, words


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


def _tests(file: Path) -> dict[str, ast.FunctionDef]:
    tree = ast.parse(file.read_text(encoding="utf-8"))
    return {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}


def _calls(node: ast.AST, name: str) -> list[ast.Call]:
    return [
        c
        for c in ast.walk(node)
        if isinstance(c, ast.Call)
        and name in (getattr(c.func, "id", ""), getattr(c.func, "attr", ""))
    ]


def test_the_held_account_rehearsal_lives_one_day_and_its_ending_judges_the_rest() -> None:
    """25 Dec 2026, on main: the held-account rehearsal lived five whole days of 34 steps (101 s
    of the file 219 s alone), differing only in the account read at its last step. It lives one
    day, left as found; each other ending is judged by the rehearsal ending itself, its words
    each named; the pre-flight test file stays at most 640 lines."""
    own = _tests(Path(__file__))
    assert not set(MOVED) & _defined(COMMAND), "a rehearsal test left beside the pre-flight tests"
    held = own[HELD]
    loops = [n for n in ast.walk(held) if isinstance(n, ast.For | ast.While)]
    assert not any(_calls(loop, "_run") for loop in loops), "the rehearsal still lives a day a case"
    assert len(_calls(held, "_run")) == 1, "the held-account rehearsal lives more than one day"
    judged = [t for t in own.values() if _calls(t, "changes") or _calls(t, "_changes")]
    words = {
        c.value
        for t in judged
        for c in ast.walk(t)
        if isinstance(c, ast.Constant) and isinstance(c.value, str)
    }
    missing = [e for e in ENDINGS if not any(e in w for w in words)]
    assert not missing, f"endings no test judges by the rehearsal ending: {missing}"
    lines = len(COMMAND.read_text(encoding="utf-8").splitlines())
    assert lines <= 640, f"the pre-flight test file is {lines} lines, over 640"
