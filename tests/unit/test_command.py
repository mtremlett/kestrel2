"""The desk's day as the runner asks for it: one step, the morning's pre-flight and the
rehearsal, each one line and a code; and the real doors a step is given, the price store's and
the day's pounds per dollar, with the archive and the Gateway played at their own doors."""

from __future__ import annotations

import inspect
import subprocess
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from itertools import count
from pathlib import Path
from typing import Any, BinaryIO
from unittest.mock import Mock, call

import pytest
import test_placing as tp
from test_paper import ACCOUNTS, HELLO, NEXT, Said, _wire
from test_reports import END, LISTED
from test_running import fast_store

from desk import (
    archive,
    audit,
    bars,
    book,
    clearance,
    command,
    command_parts,
    conformance_tape,
    gateway,
    halt,
    history,
    keeper,
    listing,
    messenger,
    paper,
    placing,
    pnl,
    running,
    running_notes,
    venues,
)
from desk.lines import TRADED, Line
from desk.messenger_parts import SMTP
from desk.orders import Settings
from desk.store import Answer, Bar, Refused

MON = datetime(2026, 11, 16, 7, 15, tzinfo=UTC)
FRI, SUNDAY = date(2026, 11, 13), datetime(2026, 11, 15, 18, tzinfo=UTC)
KEYS = {"TELEGRAM_BOT_TOKEN": "1:a", "TELEGRAM_CHAT_ID": "5"}
Probe = tuple[str, str, Exception, tuple[date, ...]]  # a pre-flight probe, its line, busy, asked
Fetch = Callable[[Line, date], tuple[Bar, ...]]


def _flat(on: date, price: str) -> Bar:
    return Bar(on, *(Decimal(price),) * 4, 0)


def _ibkr(given: Answer, _lines: object, _day: date) -> dict[Line, Answer]:
    return {command.POUND: given}


def _fetch(line: Line, before: date) -> tuple[Bar, ...]:
    """The archive: clean bars for every line, no rule buying; and a pound at $1.25."""
    if line == command.POUND:
        return (_flat(before - timedelta(days=1), "1.25"),)
    days = venues.sessions(line.venue, date(2026, 6, 1), before - timedelta(days=1))
    move = [(d, Decimal(n % 3)) for n, d in enumerate(days)]
    return tuple(Bar(d, 50 + m, 52 + m, 49 + m, Decimal(51), 900) for d, m in move)


def _world(
    patch: pytest.MonkeyPatch, fetch: Fetch = _fetch, read: list[Path] | None = None
) -> dict[bytes, Said]:
    """The archive, and a quiet Gateway answering each question as the table given back has it;
    each keeper's store the desk reads is noted in the caller's own `read`."""
    answers: dict[bytes, Said] = {b"": [], tp.FILLS: [END], tp.ACCOUNT: tp.EMPTY}

    def dial(talk: Callable[[BinaryIO, paper.Send], object], **_: float) -> object:
        asked: list[bytes] = []
        with suppress(ConnectionError):  # what it asks is learnt from a gateway that hangs up
            talk(_wire(HELLO, ACCOUNTS, NEXT), asked.append)
        return talk(_wire(HELLO, ACCOUNTS, NEXT, *answers[b"".join(asked[2:])]), lambda _: None)

    patch.setattr(archive, "fetch", fetch)
    patch.setattr(audit, "whole", lambda _data: "2 price databases whole")
    patch.setattr(audit, "canary", lambda _data, on: f"canary green: 3 lines agree on {on}")
    #: IBKR's answer for the pound, by default none: the gateway of the day says it was not asked
    ibkr = {command.POUND: Refused("the broker was not asked")}
    patch.setattr(
        history, "daily", lambda _now, **_kw: lambda lines, _day: {n: ibkr[n] for n in lines}
    )

    def saved(
        home: Path, day: date, lines: Sequence[Line]
    ) -> tuple[dict[Line, tuple[Bar, ...]], set[str]]:
        if read is not None:
            read.append(home)
        return {n: fetch(n, day) for n in lines}, set()

    patch.setattr(keeper, "saved", saved)
    patch.setattr(keeper, "pound", lambda _home, _day: Decimal("0.800000"))
    patch.setattr(paper, "dial", dial)
    patch.setattr(listing, "read", lambda _, _door: LISTED)
    real = messenger.telegram

    def phone(env: Mapping[str, str]) -> messenger.Post:
        real(env)  #: his key read as the real door reads it; Telegram played
        return Mock(side_effect=count(1))

    patch.setattr(messenger, "telegram", phone)
    patch.setattr(command, "_git", _git_says())
    real_start = subprocess.Popen  #: the evening's known answers played, never run

    def popen(args: Sequence[str], *rest: Any, **kw: Any) -> Any:
        return Mock() if "lab.known_answers" in args else real_start(args, *rest, **kw)

    patch.setattr(subprocess, "Popen", popen)
    patch.setattr(command, "_rungs", lambda _root, _now: "run, every planted answer right")
    return answers


class _Elsewhere(paper.Door):
    """A door that is not the desk's paper one, as real money's would be: it answers alike."""


def _elsewhere(patch: pytest.MonkeyPatch) -> None:
    """The desk on that door: there a red pre-flight still halts buying (O848 is paper alone)."""
    made = command._desk
    patch.setattr(
        command, "_desk", lambda *given: replace(made(*given), door=_Elsewhere(paper.DESK))
    )


def _git_says(changed: str = "", on_main: bool = True) -> Callable[..., tuple[int, str]]:
    """The code folder's git: commit abcdef0123456789, the files it says changed, on main or not."""

    def git(*words: str) -> tuple[int, str]:
        return {"status": (0, changed), "rev-parse": (0, "abcdef0123456789")}.get(
            words[0], (0 if on_main else 1, "")
        )

    return git


def test_the_day_starts_only_on_a_commit_checked_on_main_and_names_it_and_a_changed_file_refuses(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    _elsewhere(monkeypatch)
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 0
    assert "the code: commit abcdef0123 is on main, no file changed;" in capsys.readouterr().out
    assert [n.words for n in running_notes.notes(tmp_path / "desk")] == ["abcdef0123456789"]
    monkeypatch.setattr(command, "_git", _git_says(" M desk/book.py\n M desk/paper.py"))
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 1
    assert "the code: ValueError: changed since its commit: desk/book.py, desk/paper.py" in (
        capsys.readouterr().out
    )
    monkeypatch.setattr(command, "_git", _git_says(on_main=False))
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 1
    said = capsys.readouterr().out
    assert "NO-GO. the code: ValueError: commit abcdef0123 is not on main" in said


def _run(root: Path, now: datetime, *argv: str, **env: str) -> int:
    if argv == ("--preflight",):  #: green nightly records, unless a test keeps its own
        (root / "desk").mkdir(parents=True, exist_ok=True)
        for file, said in (
            ("desk/deep.record", f"SIMCITY GREEN, {now:%Y-%m-%d %H:%M} UTC"),
            ("quality.record", f"ok at {now:%Y-%m-%dT%H:%M}Z"),
        ):
            if not (root / file).exists():
                (root / file).write_text(said + "\n", encoding="utf-8")
    return _bare(root, now, *argv, **env)


def _bare(root: Path, now: datetime, *argv: str, **env: str) -> int:
    for market in conformance_tape.MARKETS if argv == ("--preflight",) else ():
        (runs := root / "conformance").mkdir(exist_ok=True)
        if not [*runs.glob(f"trades-{market}-*-1*")]:  #: today's made, unless a test keeps its own
            (runs / f"trades-{market}-{now:%Y%m%d}-0000.csv").write_text("at,step\n", "utf-8")
    return command.main(argv, {"KESTREL2_DATA": str(root)} | env, lambda: now)


def test_a_step_does_the_days_work_under_the_data_folder_and_fails_by_name_without_his_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    homes: list[Path] = []
    _world(monkeypatch, read=homes)
    fast_store(tmp_path / keeper.HOT, 51)
    assert _run(tmp_path, MON.replace(hour=5, minute=35)) == 0  # he sleeps: a knock
    assert capsys.readouterr().out == "STEP Mon 16 Nov 05:35 UTC: done.\n"
    # London open, and no key of his: the round is made on the store's bars at the pound's
    # rate, and only then the step fails, naming what he must set
    with pytest.raises(messenger.Undelivered, match="no TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID"):
        _run(tmp_path, MON.replace(hour=9, minute=5))
    desk = tmp_path / "desk"
    (note,) = running_notes.notes(desk)
    assert note.what == "orders LSE" and "none sent in this round" in note.words
    assert book.rate(desk, "USD", MON.date()) == Decimal("0.8") and not messenger.deliveries(desk)
    assert homes and set(homes) == {tmp_path}
    with pytest.raises(SystemExit, match="--preflight"):
        _run(tmp_path, MON, "--now")


def test_the_days_pound_and_the_desks_doors_are_given_no_broker_to_ask() -> None:
    for door in (command.rates, command._desk):
        assert not [p for p in inspect.signature(door).parameters if "broker" in p]
    assert not hasattr(command, "DOLLARS") and not hasattr(command_parts, "DOLLARS")


def test_the_pound_is_read_from_the_price_store_alone_the_broker_and_archive_never_asked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    today = MON.date()
    monkeypatch.setattr(archive, "fetch", lambda *_: pytest.fail("the archive was asked"))
    with bars.writing(tmp_path / keeper.HOT) as round_:
        round_.daily(command.POUND, [_flat(FRI, "1.25")])
    desk = tmp_path / "desk"
    assert command.rates(tmp_path, today) == {"GBP": 1, "USD": Decimal("0.8")}
    book.record_rates(desk, today, {"USD": Decimal("0.75")})  # a file's rate is not asked first
    assert command.rates(tmp_path, today)["USD"] == Decimal("0.8")
    rehearsal = desk / command.REHEARSALS / "20261122T180044"  # records deeper than the store
    assert command._desk(rehearsal, Mock(), tmp_path).rates(today)["USD"] == Decimal("0.8")
    with pytest.raises(ValueError, match="no pound in dollars is held fresh"):
        command.rates(tmp_path, today + timedelta(days=30))
    with pytest.raises(SystemExit, match="KESTREL2_DATA names no whole path to a folder"):
        command.main([], {"KESTREL2_DATA": ""})


def test_the_preflight_tells_the_pound_from_the_price_store_never_a_log_no_one_writes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    (tmp_path / "desk").mkdir()
    (tmp_path / "desk" / "pound.log").write_text("IBKR 1.25\n", encoding="utf-8")
    _run(tmp_path, MON, "--preflight", **KEYS)
    out = capsys.readouterr().out
    assert "the pound: a dollar is £0.800000, kept for the day from the price store;" in out
    assert "IBKR 1.25" not in out


def test_the_preflight_names_the_check_a_world_the_rungs_the_canary_and_the_checksums(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers, desk = _world(monkeypatch), tmp_path / "desk"
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 0
    assert capsys.readouterr().out == (
        "PREFLIGHT Mon 16 Nov: READY. his phone: 'pre-flight 2026-11-16' delivered, number 1; the "
        "email: no SMTP_ setting, his phone alone; the Gateway: it answered; the kill switch: off, "
        "and drilled today; the paper account: it is the desk's book; prices: 26 lines to trade on;"
        " the pound: a dollar is £0.800000, kept for the day from the price store; the order test: "
        "the newest conformance run is 0 days old, of Mon 16 Nov in London and the newest "
        "conformance run is 0 days old, of Mon 16 Nov in New York; the tickets: none handed; "
        "halts: none in force; the code: commit abcdef0123 is on main, no file changed; "
        "the last deep run: SIMCITY GREEN, 2026-11-16 07:15 UTC; "
        "the quality record: ok at 2026-11-16T07:15Z; "
        "the lines' checksums: 2 price databases whole; a canary bar across two sources: "
        "canary green: 3 lines agree on 2026-11-13; "
        + "; ".join(f"{name}: not built" for name in command.UNBUILT)
        + "; the rungs' known answers: run, every planted answer right.\n"
    )
    assert clearance.checks(desk)[-1].found == () and len(running_notes.notes(desk)) == 1
    assert book.rate(desk, "USD", MON.date()) == Decimal("0.8")  # the pound is kept
    called = halt.call(desk, MON, "a crash")  # a halt: ready, and said at the front
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 0
    assert "Nov: READY, BUT NO BUY GOES: a halt is in force. his" in capsys.readouterr().out
    halt.lift(desk, called, MON, "over")
    # no key, the switch pulled, and shares on the account that are not the book's: each named
    answers[tp.ACCOUNT] = tp.BARE
    book.turn(desk, book.Switch.ON, MON, "his word")
    assert _run(tmp_path, MON + timedelta(minutes=1), "--preflight") == 1
    line = capsys.readouterr().out
    assert line.startswith("PREFLIGHT Mon 16 Nov: NOT READY. his phone: ValueError: no TELEGRAM")
    assert "the kill switch: ValueError: the kill switch is on, pulled at" in line
    assert "the paper account: it is the desk's book, but IITU parked alone" in line
    assert ". Ready: the email: no SMTP_ setting, his phone alone; the Gateway: it answered" in line
    assert "prices: 26 lines to trade on; the pound" in line

    def shut(_talk: object) -> object:
        raise ConnectionRefusedError

    monkeypatch.setattr(paper, "dial", shut)  # a Gateway that does not answer, and no prices
    monkeypatch.setattr(keeper, "saved", lambda _home, _day, lines: ({n: () for n in lines}, set()))
    assert _run(tmp_path, MON + timedelta(minutes=2), "--preflight", **KEYS) == 1
    line = capsys.readouterr().out
    assert "the Gateway: ConnectionError: The paper Gateway does not answer: its port" in line
    assert "prices: ValueError: no line has a bar of the session before" in line
    # an untrusted pound is named in the line and nothing is kept for the day
    tue = MON + timedelta(days=1)
    monkeypatch.setattr(keeper, "pound", lambda *_: (_ for _ in ()).throw(keeper.Stale("none")))
    assert _run(tmp_path, tue, "--preflight", **KEYS) == 1
    assert "the pound: ValueError: none" in capsys.readouterr().out
    assert str(tue.date()) not in (desk / book.RATES).read_text(encoding="utf-8")


def test_each_preflight_line_is_kept_on_record(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    said = []
    for _ in range(2):
        _run(tmp_path, MON, "--preflight", **KEYS)
        said.append(capsys.readouterr().out.strip())
    record = tmp_path / "desk" / "preflight.record"
    assert record.exists(), "the pre-flight left no record of its line"
    assert record.read_text(encoding="utf-8").splitlines() == said


def test_the_preflight_reads_the_quality_record_where_the_nightly_job_writes_it_and_a_red_one_halts_buying(  # noqa: E501 - the box's named check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    _elsewhere(monkeypatch)
    red = "RED: VUSA's last bar is 3 sessions old at 2026-11-16T06:45Z"
    (tmp_path / "quality.record").write_text(red + "\n", encoding="utf-8")  # where quality writes
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 1
    line = capsys.readouterr().out
    assert f"NO-GO. the quality record: ValueError: {red}" in line, line
    assert halt.in_force(tmp_path / "desk")


def test_each_record_the_preflight_reads_is_read_from_the_one_home_its_writer_writes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One home a record (command.RECORD_HOMES), its writer's and the pre-flight's (#6232)."""
    from desk import conformance, quality

    _world(monkeypatch)
    _elsewhere(monkeypatch)
    homes = {name: tmp_path / home for name, home in command.RECORD_HOMES.items()}
    assert homes["trades"].name == conformance.ROOT and not hasattr(command, "HOME_KEPT")
    monkeypatch.setattr(quality, "check_records", lambda *_: ["VUSA: planted at the writer"])
    said = quality.record_run(homes["quality.record"], Mock(), MON)  # its own writer
    homes["deep.record"].mkdir()
    homes["trades"].mkdir()
    deep, green = homes["deep.record"] / "deep.record", "SIMCITY GREEN, 2026-11-15 23:40 UTC"
    deep.write_text(green + "\n", encoding="utf-8")
    (homes["trades"] / "trades-london-20261113-1005.csv").write_text("at,step\n", encoding="utf-8")
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 1, "a red quality night read as ready"
    line = capsys.readouterr().out
    assert f"the quality record: ValueError: {said}" in line, line
    assert f"the last deep run: {green}" in line, line
    assert "the newest conformance run is 3 days old" in line, line
    assert halt.in_force(tmp_path / "desk"), "a red record the pre-flight read halted nothing"


def test_a_deep_or_quality_record_older_than_its_cadence_is_not_ready_with_its_age_and_a_fresh_one_passes(  # noqa: E501 - the box's named check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    (tmp_path / "desk").mkdir()
    deep, quality = tmp_path / "desk" / "deep.record", tmp_path / "quality.record"
    deep.write_text("SIMCITY GREEN, 2026-11-13 21:40 UTC\n", encoding="utf-8")  # a weekend old
    quality.write_text("ok at 2026-11-16T07:00Z\n", encoding="utf-8")
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 0
    assert "the quality record: ok at 2026-11-16T07:00Z" in capsys.readouterr().out
    deep.write_text("SIMCITY GREEN, 2026-11-10 21:40 UTC\n", encoding="utf-8")
    quality.write_text("ok, no date\n", encoding="utf-8")
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 1
    line = capsys.readouterr().out
    assert "NOT READY. the last deep run: Stale: 130 hours old, over its 72" in line
    assert "the quality record: Stale: no date on it" in line
    assert not halt.in_force(tmp_path / "desk")


def test_a_preflight_with_no_conformance_run_since_the_last_trading_day_is_not_ready(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    _elsewhere(monkeypatch)
    runs = tmp_path / "conformance"
    runs.mkdir()
    (runs / "trades-london-20261106-1005.csv").write_text("at,step\n", encoding="utf-8")
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 1, "a week-old order test read as ready"
    said = capsys.readouterr().out
    assert "NO-GO" in said and "conformance run" in said and "10 days old" in said
    assert [h.by for h in halt.in_force(tmp_path / "desk")] == [command.PREFLIGHT]


def test_a_preflight_with_a_stale_order_test_halts_buying_until_one_has_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _world(monkeypatch)
    _elsewhere(monkeypatch)
    runs, desk = tmp_path / "conformance", tmp_path / "desk"
    runs.mkdir()
    (runs / "trades-london-20261106-1005.csv").write_text("at,step\n", encoding="utf-8")
    his = halt.call(desk, MON, "his word")
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 1
    assert [h.by for h in halt.in_force(desk)] == [his.by, command.PREFLIGHT]
    (runs / "trades-london-20261113-1005.csv").write_text("at,step\n", encoding="utf-8")
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 0  # Friday's, read on Monday: current
    assert halt.in_force(desk) == (his,)


def test_the_preflight_proves_his_phone_by_a_delivered_message(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A refused message, or one unrecorded, is NO-GO by name; a delivered one is not sent again."""
    _world(monkeypatch)
    _elsewhere(monkeypatch)
    desk, name = tmp_path / "desk", "'pre-flight 2026-11-16'"
    refused = Mock(side_effect=messenger.Undelivered("refused, 403"))
    monkeypatch.setattr(messenger, "telegram", lambda _env: refused)
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 1 and not messenger.deliveries(desk)
    assert "NO-GO. his phone: Undelivered: refused, 403" in capsys.readouterr().out
    assert [h.by for h in halt.in_force(desk)] == [command.PREFLIGHT]
    monkeypatch.setattr(messenger, "telegram", lambda _env: Mock(return_value=7))
    monkeypatch.setattr(messenger, "deliveries", lambda _root: ())  # taken, but not on record
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 1
    said = capsys.readouterr().out
    assert f"NO-GO. his phone: Undelivered: no {name} on the delivery record" in said
    monkeypatch.undo()
    _world(monkeypatch)
    _elsewhere(monkeypatch)
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 0 and not halt.in_force(desk)
    assert f"READY. his phone: {name} delivered, number 7;" in capsys.readouterr().out
    (told,) = messenger.deliveries(desk)
    assert told.name == name.strip("'") and "his phone" in told.text


def test_a_no_go_preflight_halts_buying_and_the_next_ready_one_lifts_its_halt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A red record halts buying under the pre-flight's name; the next READY lifts it, never his."""
    _world(monkeypatch)
    _elsewhere(monkeypatch)
    desk, record = tmp_path / "desk", tmp_path / "quality.record"
    his = halt.call(desk, MON, "his word")
    assert _run(tmp_path, MON, "--preflight") == 1 and halt.in_force(desk) == (his,)  # NOT READY
    desk.mkdir(exist_ok=True)
    record.write_text("RED: BROKEN", encoding="utf-8")
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 1
    assert "NO-GO" in capsys.readouterr().out
    (own,) = (h for h in halt.in_force(desk) if h.by == command.PREFLIGHT)
    assert not own.his and "RED: BROKEN" in own.why
    record.unlink()
    tue = MON + timedelta(days=1)
    assert _run(tmp_path, tue, "--preflight", **KEYS) == 0
    assert "READY, BUT NO BUY GOES" in capsys.readouterr().out and halt.in_force(desk) == (his,)
    assert halt.kept(desk)[-1].lifted == (tue, command.CLEARED, command.PREFLIGHT)


def test_a_preflight_whose_no_go_cause_is_gone_lifts_its_halt_though_another_probe_is_not_ready(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """O365: a cleared NO-GO lifts though another probe is NOT READY; no key, its halt stays."""
    _world(monkeypatch)
    _elsewhere(monkeypatch)
    monkeypatch.setattr(messenger, "deliveries", lambda _root: ())  # his phone unheard: NO-GO
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 1
    (own,) = halt.in_force(desk := tmp_path / "desk")
    monkeypatch.undo()
    _world(monkeypatch)
    _elsewhere(monkeypatch)
    tue = MON + timedelta(days=1)
    assert _run(tmp_path, tue, "--preflight") == 1 and halt.in_force(desk) == (own,)  # no key
    assert "NOT READY, BUT NO BUY GOES: a halt is in force." in capsys.readouterr().out
    book.turn(desk, book.Switch.ON, tue, "his word")  # heard, records read, the switch NOT READY
    assert _run(tmp_path, tue, "--preflight", **KEYS) == 1
    said = capsys.readouterr().out.splitlines()[-1]
    assert "NOT READY. " in said and f"lifted the halt it {own.since}" in said
    assert not halt.in_force(desk)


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


def test_a_real_step_is_followed_by_the_hourly_pnl_once_an_hour(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    told, post = Mock(return_value="the day so far"), Mock(side_effect=range(1, 9))
    monkeypatch.setattr(pnl, "told", told)
    monkeypatch.setattr(conformance_tape, "told", lambda *_: "")  #: its own test: progress's
    monkeypatch.setattr(pnl, "spans_told", lambda *_: ", spans")
    _world(monkeypatch)
    desk, open_london = command._desk(tmp_path, post, tmp_path), MON.replace(hour=9, minute=0)
    for moment in (open_london, open_london + timedelta(minutes=5), open_london.replace(hour=10)):
        command.hourly(desk, moment)
    assert [call.args[0] for call in post.call_args_list] == ["the day so far, spans"] * 2
    assert told.call_args.args[-1] == open_london.replace(hour=10)
    post = Mock(side_effect=range(1, 9))
    monkeypatch.setattr(pnl, "told", Mock(side_effect=AssertionError("profit told while down")))
    monkeypatch.setattr(gateway, "known", Mock(return_value=gateway.Known(gateway.State.HIS, "x")))
    desk, at = command._desk(tmp_path / "down", post, tmp_path), MON.replace(hour=9, minute=0)
    command.hourly(desk, at)
    said = post.call_args.args[0]
    assert "NOT trading: the paper Gateway is down since 09:00 UK" in said
    assert "orders are not sent" in said and "filled" not in said and "✅" not in said


def test_the_email_fallback_is_wired_only_when_his_smtp_settings_are_set(tmp_path: Path) -> None:
    now = MON.replace(hour=21)
    env = {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "1"}
    assert command._doors(env, tmp_path, now)[1] is None
    smtp = dict(zip(SMTP, ("h", "465", "u", "p", "to"), strict=True))
    assert command._doors(env | smtp, tmp_path, now)[1] is not None
    with pytest.raises(ValueError, match="SMTP_TO"):
        command._doors(env | smtp | {"SMTP_TO": ""}, tmp_path, now)
    desk, mail = command._desk(tmp_path, Mock(side_effect=range(1, 9)), tmp_path), Mock()
    for moment in (MON.replace(hour=21, minute=40), MON.replace(hour=21, minute=45)):
        running._say(replace(desk, mail=mail), moment, running.UNASKED)
    (call,) = mail.call_args_list
    assert call.args[0].startswith("Kestrel desk: summary")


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


def test_the_paper_capital_is_his_pot_of_234000() -> None:
    """His ruling of 4 Dec (DECISIONS, O233): the paper desk trades his pot, 234,000 pounds."""
    assert Decimal(234_000) == command.CAPITAL
    assert Decimal(9_360) == command.CAPITAL * Settings(command.CAPITAL).day_loss


def test_a_venue_the_keeper_has_not_readied_parks_only_its_own_lines(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def keeper_saved(
        _home: Path, day: date, lines: Sequence[Line]
    ) -> tuple[dict[Line, tuple[Bar, ...]], set[str]]:
        if any(line.venue == "US" for line in lines):
            raise keeper.Stale(f"{lines[0].symbol}: no US bars before {day} are held", (day,))
        return {line: (_flat(day, "50"),) for line in lines}, set()

    monkeypatch.setattr(keeper, "saved", keeper_saved)
    held, parked = command._desk(tmp_path, Mock(), tmp_path).held(MON.date())
    london = {line for line in TRADED if line.venue == "LSE"}
    us = {line.symbol for line in TRADED if line.venue == "US"}
    assert set(held) == london and set(parked) == us
    command._desk(tmp_path, Mock(), tmp_path).held(MON.date())
    (note,) = running_notes.notes(tmp_path)
    assert note.what == "trouble US not readied" and "no US bars" in note.words


def _probe(mp: pytest.MonkeyPatch, tmp: Path, cap: pytest.CaptureFixture[str], c: Probe) -> None:
    (probe, name, busy, on), desk, _ = c, tmp / "desk", _world(mp)
    _elsewhere(mp)
    mp.setattr(audit, probe, asked := Mock(side_effect=[audit.Broken("RED"), "ok", busy]))
    for code, wanted, halts in (
        (1, f"NO-GO. {name}: Broken: RED", [command.PREFLIGHT]),
        (0, f"{name}: ok;", []),  # green: its own halt lifts
        (1, f"NOT READY. {name}: {type(busy).__name__}: {busy}", []),
    ):
        assert _run(tmp, MON, "--preflight", **KEYS) == code
        assert wanted in cap.readouterr().out and [h.by for h in halt.in_force(desk)] == halts
    assert asked.call_args_list == [call(tmp, *on)] * 3


def test_the_preflight_sets_the_last_sessions_closes_beside_a_second_source_and_a_red_canary_halts_buying(  # noqa: E501 the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _probe(monkeypatch, tmp_path, capsys, ("canary", command.CANARY, audit.Unknown("no"), (FRI,)))


def test_the_preflight_checks_the_price_databases_whole_and_a_broken_one_halts_buying(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _probe(monkeypatch, tmp_path, capsys, ("whole", command.SUMS, OSError("locked"), ()))
