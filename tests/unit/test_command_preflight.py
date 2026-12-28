"""The morning pre-flight clears what an order test left resting, through the desk step's own
clear-up, before it reads the paper account, and names each order it cleared."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import test_command as tc

from desk import clearance, command, halt, paper, tickets

MON = datetime(2026, 12, 21, 7, 15, tzinfo=UTC)


def test_the_preflight_cancels_what_an_order_test_left_resting_before_it_reads_the_account(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Fri 18 Dec 20:53 the US order test lost its link and left a 1 MU buy limit and a 1 MU sell
    stop resting under its own client; the desk's step clears exactly those before its check,
    and the pre-flight read them as not the desk's book. It asks the same clear-up first."""
    asked: list[str] = []
    cleared = ["conf6us2053-MU: buy limit for 1 cancelled", "conf6us2053-MU-stop: stop cancelled"]

    def leftovers(*_: object) -> list[str]:
        asked.append("leftovers")
        return cleared

    def check(*_: object) -> SimpleNamespace:
        asked.append("account")
        return SimpleNamespace(found=())

    monkeypatch.setattr(command, "order_test_leftovers", leftovers)
    monkeypatch.setattr(clearance, "check", check)
    line = command._account(tmp_path, MON, paper.Door(paper.DESK))
    assert asked == ["leftovers", "account"], f"the account was read before the clear-up: {asked}"
    assert line.startswith("it is the desk's book"), line
    assert all(order in line for order in cleared), f"the cleared orders unnamed: {line}"


def test_a_nightly_record_not_on_file_lifts_no_halt_and_is_named_not_ready(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A nightly record the pre-flight cannot find is NOT READY and named, never ready and never
    a NO-GO; its own halt is lifted only on a price check it read green, never on a missing one,
    and a missing SimCity night keeps none."""
    tc._world(monkeypatch)
    tc._elsewhere(monkeypatch)
    desk, names = tmp_path / "desk", [name for name, _ in command.JOB_RECORDS]
    assert tc._bare(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1, "no nightly record: READY"
    line = capsys.readouterr().out
    assert "NOT READY. " in line and "NO-GO" not in line, line
    wrong = line.partition(" Ready: ")[0]
    assert all(f"{name}: " in wrong for name in names), f"a missing record unnamed: {line}"
    assert not halt.in_force(desk), "a record not on file is no NO-GO"
    (tmp_path / "quality.record").write_text("RED: BROKEN\n", encoding="utf-8")
    assert tc._bare(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1
    assert "NO-GO" in capsys.readouterr().out
    (own,) = (h for h in halt.in_force(desk) if h.by == command.PREFLIGHT)
    (tmp_path / "quality.record").unlink()
    tue, green = tc.MON + timedelta(days=1), "SIMCITY GREEN, 2026-11-17 07:00 UTC"
    (desk / "deep.record").write_text(f"{green}\n", encoding="utf-8")
    assert tc._bare(tmp_path, tue, "--preflight", **tc.KEYS) == 1, "a missing price check: READY"
    line = capsys.readouterr().out
    wrong, _, ready = line.partition(" Ready: ")
    assert "NOT READY, BUT NO BUY GOES" in wrong and f"{names[1]}: " in wrong, line
    assert f"{names[0]}: {green}" in ready, line
    assert halt.in_force(desk) == (own,), "a red price check's halt lifted once its record went"
    (desk / "deep.record").unlink()
    (tmp_path / "quality.record").write_text("ok at 2026-11-17T07:00Z\n", encoding="utf-8")
    assert tc._bare(tmp_path, tue, "--preflight", **tc.KEYS) == 1, "a missing deep run: READY"
    assert not halt.in_force(desk), "a missing SimCity night kept a halt"


def _kept(data: Path, faults: list[str], ago: timedelta) -> None:
    """The ladder's own kept record of its last known-answer run, as its one writer keeps it."""
    path = data / "judge" / "known_answers.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    ran = (tc.MON - ago).isoformat()
    path.write_text(json.dumps({"ladder": "m1", "faults": faults, "ran": ran}) + "\n", "utf-8")


def test_the_preflight_names_the_rungs_known_answers_from_their_last_kept_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A planted answer found wrong last night is named and not ready, never a halt; a clean
    run of the last day is read as ready; a run three days old is named not ready."""
    real = command._rungs
    tc._world(monkeypatch)
    monkeypatch.setattr(command, "_rungs", real)
    name = "the rungs' known answers: "
    _kept(tmp_path, ["cost: the planted loser passed"], timedelta(hours=2))
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1, "a wrong answer: READY"
    line = capsys.readouterr().out
    wrong = line.partition(" Ready: ")[0]
    assert "NOT READY" in wrong and "NO-GO" not in line, line
    assert name in wrong and "the planted loser passed" in wrong, line
    assert not halt.in_force(tmp_path / "desk"), "a ladder fault is no reason to halt buying"
    _kept(tmp_path, [], timedelta(hours=2))
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 0
    line = capsys.readouterr().out
    assert name in line and f"{name}not built" not in line, line
    _kept(tmp_path, [], timedelta(days=3))
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1, "a run 3 days old: READY"
    assert name in capsys.readouterr().out.partition(" Ready: ")[0]


def _tickets(root: Path, day: str) -> None:
    """A tickets file of one strategy, decided on the close of the day given."""
    row = {
        "strategy": "trend-a",
        "tier": "passed",
        "symbols": ["SPY"],
        "answer": {"verdict": "pass"},
        "judged": tickets.DOLLARS,
    }
    (root / tickets.TICKETS_ON).write_text(json.dumps({"day": day, "tickets": [row]}), "utf-8")


def test_the_preflight_says_whether_the_tickets_can_buy_today(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Mon 16 Nov: the last US close is Fri 13 Nov. A file of Thu 12 Nov buys nothing today and
    is said not ready with both days; one of Fri 13 Nov is said ready with its strategy."""
    tc._world(monkeypatch)
    desk = tmp_path / "desk"
    desk.mkdir(parents=True, exist_ok=True)
    _tickets(desk, "2026-11-12")
    tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS)
    wrong = capsys.readouterr().out.partition(" Ready: ")[0]
    assert "the tickets: " in wrong, f"no line mentions the tickets: {wrong}"
    assert "2026-11-12" in wrong and "2026-11-13" in wrong, wrong
    assert not [h for h in halt.in_force(desk) if h.by == command.PREFLIGHT], "tickets halted"
    _tickets(desk, "2026-11-13")
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 0
    line = capsys.readouterr().out
    assert "the tickets: " in line and "trend" in line.partition("the tickets: ")[2], line
    assert not halt.in_force(desk), "tickets lifted or called a halt"


def test_the_preflight_parks_a_line_the_account_differs_on_and_stops_only_for_a_stranger(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """7 Dec, VHYG: one line's difference is parked alone; a stranger's order is still NOT READY."""
    door = paper.Door(paper.DESK)
    line = "VHYG: the desk's own stop resting at the broker is for 25, the desk's book 24"
    stranger = f"VHYG: an order resting at the broker to BUY 1, {clearance.NOT_OURS}"
    for found in ((line,), (line, stranger)):
        monkeypatch.setattr(clearance, "check", lambda *_, f=found: clearance.Check(tc.MON, f))
        if found == (line,):
            assert (
                command._account(tmp_path, tc.MON, door)
                == "it is the desk's book, but VHYG parked alone"
            )
        else:
            with pytest.raises(
                ValueError, match="it is not the desk's book: VHYG: an order resting"
            ):
                command._account(tmp_path, tc.MON, door)
