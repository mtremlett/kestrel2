"""The checks that wait on the operator's PC stand in one line, and a ship ticks its own card.
What a run says while it is stopped is no red."""

from __future__ import annotations

import contextlib
import os
import subprocess
import sys
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

import check


@pytest.fixture(autouse=True)
def no_holder(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests run inside a check that holds a turn; each starts as if none did."""
    monkeypatch.delenv("KESTREL_CHECK_HOLDER", raising=False)


def _waits(name: str, went: list[str], allowed: str, patch: pytest.MonkeyPatch) -> threading.Thread:
    """A check that joins the line now, and says its name when its turn comes."""
    line = Path(os.environ["KESTREL_CHECK_TURNS_IN"], "check-line")
    joined = len(list(line.glob("*")))
    patch.setenv("KESTREL_CHECK_TURNS", allowed)

    def check_once() -> None:
        with check.turn():
            went.append(name)

    waiting = threading.Thread(target=check_once, daemon=True)
    waiting.start()
    for _ in range(100):
        if len(list(line.glob("*"))) > joined:
            break
        waiting.join(0.01)
    return waiting


def test_the_check_that_waited_longest_goes_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """25 December: a ship 28 s younger than SimCity's took the turn it was waiting for."""
    monkeypatch.setenv("KESTREL_CHECK_TURNS", "1")
    monkeypatch.setenv("KESTREL_CHECK_TURNS_IN", str(tmp_path))
    monkeypatch.setattr(check, "WAIT_SECONDS", 0.2)
    went: list[str] = []
    with check.turn():
        older = _waits("older", went, "1", monkeypatch)
        monkeypatch.setattr(check, "WAIT_SECONDS", 0.001)  # the younger looks far more often
        younger = _waits("younger", went, "1", monkeypatch)
    older.join(5)
    younger.join(5)
    assert went == ["older", "younger"]
    assert not list((tmp_path / "check-line").glob("*")), "a place was left in the line"


def test_a_dead_check_in_the_line_holds_nobody_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KESTREL_CHECK_TURNS", "1")
    monkeypatch.setenv("KESTREL_CHECK_TURNS_IN", str(tmp_path))
    (tmp_path / "check-line").mkdir()
    dead = tmp_path / "check-line" / f"{1:020d}-1-1-1"
    dead.touch()
    os.utime(dead, (1, 1))
    took = threading.Thread(target=lambda: check.turn().__enter__(), daemon=True)
    took.start()
    took.join(5)
    assert not took.is_alive()
    assert not dead.exists()


def test_a_check_allowed_fewer_turns_leaves_the_last_one_to_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KESTREL_CHECK_TURNS", "1")
    monkeypatch.setenv("KESTREL_CHECK_TURNS_IN", str(tmp_path))
    monkeypatch.setattr(check, "WAIT_SECONDS", 0.01)
    went: list[str] = []
    with check.turn():
        one = _waits("one", went, "1", monkeypatch)
        _waits("two", went, "2", monkeypatch).join(5)
        assert went == ["two"]
    one.join(5)


def test_a_body_that_ticks_another_card_is_refused() -> None:
    """RB-846: SimCity's ship carried a text file another builder had left."""
    with pytest.raises(SystemExit, match="paper-b.*money-a"):
        check.said_for("t", "x\n\nTicks: paper-b\n", "", "money-a")
    assert check.said_for("t", "x\n\nTicks: money-a\n", "", "money-a") == "x\n\nTicks: money-a\n"
    assert check.said_for("t", "x\n", "", "money-a") == "x\n\nTicks: money-a\n"
    other = "x\n\nTicks: none: mends the check, no box\n"
    assert check.said_for("t", other, "", "money-a") == other


@pytest.mark.parametrize("red", ["lint", "rules", ""])
def test_a_ship_red_on_a_quick_rule_is_told_before_it_waits_in_the_line(
    red: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """25 December: SimCity's ship waited 40 minutes with a function one line over its limit."""
    did: list[str] = []

    def ran(name: str, _: list[str]) -> tuple[str, int, float]:
        did.append(name)
        return name, int(name == red), 0.0

    @contextlib.contextmanager
    def turn() -> Iterator[None]:
        did.append("its turn")
        yield

    monkeypatch.setattr(check, "run", ran)
    monkeypatch.setattr(check, "turn", turn)
    assert check._in_turn([("unit", ["pytest", "tests/unit"])]) == int(bool(red))
    whole = ["format", "lint", "rules", "its turn", "unit"]
    assert did == (whole[: whole.index(red) + 1] if red else whole)


def test_a_red_a_run_says_only_while_it_is_stopped_is_dropped_and_one_before_is_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """pytest calls the test in hand red when its worker is stopped a moment before itself."""
    stop, says = subprocess.Popen.kill, "print('FAILED test_a', flush=True)"
    with (tmp_path / "said.txt").open("wb") as out:

        def stopped(child: subprocess.Popen[bytes]) -> None:
            out.write(b"FAILED test_b")
            out.flush()
            stop(child)

        monkeypatch.setattr(subprocess.Popen, "kill", stopped)
        command = [sys.executable, "-c", f"import time; {says}; time.sleep(99)"]
        assert check._ended(command, tmp_path, 5.0, out) is None
    assert (tmp_path / "said.txt").read_text().split() == ["FAILED", "test_a"]
