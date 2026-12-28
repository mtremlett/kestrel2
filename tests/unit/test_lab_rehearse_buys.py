"""Tomorrow's buys rehearsed: a good evening gives tickets, each planted fault gives none and says
why, and the real folders are as they were."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import pytest
from test_lab_judge_fresh import BLEND, MONDAY
from test_lab_judge_fresh import home as store  # noqa: F401 - the fixture, by this name
from test_lab_judge_handoff import DAY, _keep
from test_lab_judge_handoff import home as copied  # noqa: F401 - the fixture, by this name
from test_lab_judge_trial import AFTER, FX, _answer, _door

from desk import bars, book, halt, venues
from desk.command import PREFLIGHTS, ROOT
from lab import judge_counted, rehearse_buys
from lab.judge_final import Verdict

HERE = Path(__file__).parents[2]
MORNING = venues.sessions("LSE", DAY + timedelta(1), DAY + timedelta(9))[0]


def _uncounted(home: Path) -> None:
    """The counts kept are another ladder's: what stopped the buys of Mon 28 Dec 2026."""
    kept = home / judge_counted.KEPT_COUNTS
    kept.write_text(kept.read_text("utf-8").replace(judge_counted.mark(), "0" * 64), "utf-8")


def _no_go(home: Path) -> None:
    (home / ROOT / PREFLIGHTS).write_text("PREFLIGHT Mon 19 Oct: NO-GO. planted\n", "utf-8")


FAULTS: dict[str, Callable[[Path], object]] = {
    "not counted": _uncounted,
    "death lines written": lambda home: _keep(home / ROOT, BLEND, DAY),
    "a halt is in force": lambda home: halt.call(home / ROOT, AFTER, "planted", "a test"),
    "the last pre-flight is NO-GO": _no_go,
}


def test_a_good_evening_has_tickets(copied: Path) -> None:  # noqa: F811
    _answer(copied, Verdict.PAPER_TRIAL, ("luck",), 3.2)
    assert rehearse_buys.rehearse(copied, _door, AFTER, MORNING) == (1, f"{BLEND}; 0 left out")


@pytest.mark.parametrize("why", FAULTS)
def test_each_planted_fault_has_none_and_says_why(copied: Path, why: str) -> None:  # noqa: F811
    _answer(copied, Verdict.PAPER_TRIAL, ("luck",), 3.2)
    FAULTS[why](copied)
    count, said = rehearse_buys.rehearse(copied, _door, AFTER, MORNING)
    assert count == 0
    assert why in said


def test_tickets_of_an_older_close_than_the_mornings_are_none(copied: Path) -> None:  # noqa: F811
    _answer(copied, Verdict.PAPER_TRIAL, ("luck",), 3.2)
    count, said = rehearse_buys.rehearse(copied, _door, AFTER, MORNING + timedelta(1))
    assert (count, "decided on the close" in said) == (0, True)


def _whole(folder: Path) -> dict[str, tuple[int, bytes]]:
    """Every file but SQLite's own reader marks, which each reader of the store shares."""
    return {
        str(p): (p.stat().st_mtime_ns, p.read_bytes())
        for p in sorted(folder.rglob("*"))
        if p.is_file() and not p.name.endswith(("-shm", "-wal"))
    }


def _run(*args: str, home: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ | {"KESTREL2_DATA": str(home), "PYTHONUTF8": "1"}
    ran = [sys.executable, *args]
    return subprocess.run(  # noqa: S603 - the desk's own Python
        ran, cwd=HERE, env=env, capture_output=True, text=True, check=False
    )


def test_the_command_rehearses_the_next_morning_and_leaves_the_real_folder_alone(
    store: Path,  # noqa: F811
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """Friday's close held, Monday's not yet in: carried, a ticket. Then the count is lost: none."""
    _keep(store / ROOT, BLEND, MONDAY.date() - timedelta(9))
    book.record_rates(store / ROOT, MONDAY.date(), {"USD": FX})
    record = tmp_path_factory.mktemp("kept") / "record.jsonl"
    asked = ("-m", "lab.rehearse_buys", "--at", MONDAY.isoformat(), "--record", str(record))
    before = _whole(store)
    good = _run(*asked, home=store)
    assert good.stdout.startswith(f"REHEARSED for Tue 22 Dec: tickets 1: {BLEND}"), good
    assert (good.returncode, len(good.stdout.splitlines())) == (0, 1)
    assert _whole(store) == before
    _uncounted(store)
    bad = _run(*asked, home=store)
    assert (bad.returncode, "tickets 0: " in bad.stdout) == (1, True), bad
    assert [json.loads(row)["tickets"] for row in record.read_text("utf-8").splitlines()] == [1, 0]
    late = _run(*asked[:3], (MONDAY + timedelta(3)).isoformat(), home=store)
    assert (late.returncode, "last finished session" in late.stdout) == (1, True), late
    (store / bars.HISTORY).write_bytes(b"torn" * 999)
    torn = _run(*asked, home=store)
    assert (torn.returncode, "tickets not known" in torn.stdout) == (2, True), torn


TRIES = """
import os, socket, sqlite3, sys
from pathlib import Path
from lab import rehearse_buys
real, copy, inside = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] == "inside"
rehearse_buys.fence((real,), (copy,) if inside else ())
(copy / "mine").write_text("x")
tries = {
    "write": lambda: (real / "kept").write_text("x"),
    "add": lambda: (real / "kept").open("a"),
    "remove": lambda: (real / "kept").unlink(),
    "over": lambda: os.replace(copy / "mine", real / "kept"),
    "folder": lambda: (real / "new").mkdir(),
    "store": lambda: sqlite3.connect(real / "new.db"),
    "network": lambda: socket.create_connection(("127.0.0.1", 9), 1),
    "read": lambda: (real / "kept").read_text(),
}
for name, ask in tries.items():
    try:
        ask()
    except PermissionError:
        continue
    print(name)
"""


@pytest.mark.parametrize(("where", "done"), [("outside", ["read"]), ("inside", [])])
def test_the_fence_refuses_every_write_to_the_real_folder(
    tmp_path: Path, where: str, done: list[str]
) -> None:
    real, copy = tmp_path / "real", tmp_path / "copy"
    real.mkdir()
    copy.mkdir()
    (real / "kept").write_text("whole", "utf-8")
    ran = _run("-c", TRIES, str(real), str(copy), where, home=copy)
    assert (ran.returncode, ran.stdout.split()) == (0, done), ran.stderr
    assert [p.name for p in real.iterdir()] == ["kept"]
    assert (real / "kept").read_text("utf-8") == "whole"
