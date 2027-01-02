"""NO UNIT TEST DIALS OUT, AND THE SLOWEST HAS A CEILING.

A socket a unit test connects, by any door, reaches only a server on this machine at a port the
system handed out (RB-629): every broker port is lower and every other host is refused. No mark
lifts it: a test that needs an answer stubs the call or serves it on port 0.

THE SLOWEST UNIT TEST HAS A CEILING (O352, his Mon 7 Dec 'I need the tests to take seconds').

A unit test whose call runs longer than BUDGET.json's max_seconds_per_unit_test fails on GitHub,
naming its seconds, so a lane's inner loop cannot grow slow unseen. On the operator's PC, whose
load can slow any test, it is told and not failed (his 22 Dec, O655). The ceiling is only lowered
(tests/guards/test_workflow.py); its figure lives in BUDGET.json alone.

A CARD'S ROW IS PARSED ONCE A PROCESS, not at each question of the board (RB-931): two thirds of
some board tests' time was the same card files, proved again by their cases for the count of tries.
"""

from __future__ import annotations

import dataclasses
import json
import os
import socket
import sys
from collections.abc import Callable, Generator
from pathlib import Path
from types import MappingProxyType, ModuleType
from typing import Any

import pytest
from _pytest.terminal import TerminalReporter

CEILING = float(
    json.loads((Path(__file__).resolve().parents[2] / "BUDGET.json").read_text(encoding="utf-8"))[
        "max_seconds_per_unit_test"
    ]
)


ON_GITHUB = bool(os.environ.get("CI"))  #: read once: a test that unsets CI escapes nothing


HANDED_OUT = 10_000  #: port 0 gives one above this, on Windows and Linux; no broker listens there
LOOPBACK = ("127.0.0.1", "::1", "localhost")


def refused(address: object) -> str:
    """Why a unit test may not connect to this address, else nothing (a unix path is no dial)."""
    if not isinstance(address, tuple) or (address[0] in LOOPBACK and address[1] >= HANDED_OUT):
        return ""
    return f"a unit test may not dial {address[0]} port {address[1]} (RB-629): stub the call"


def guarded(connect: Callable[..., object]) -> Callable[..., object]:
    """The socket's own connect, refusing first: nothing is sent to a refused address."""

    def dial(sock: socket.socket, address: object) -> object:
        if said := refused(address):
            raise RuntimeError(said)
        return connect(sock, address)

    return dial


@pytest.fixture(scope="session", autouse=True)
def _no_test_dials_out() -> Generator[None]:
    """Both of a socket's connects are guarded while the unit tests run."""
    with pytest.MonkeyPatch.context() as patch:
        for name in ("connect", "connect_ex"):
            patch.setattr(socket.socket, name, guarded(getattr(socket.socket, name)))
        yield


class RowsOnce:
    """`lab.card_rows` as the count of tries reads it: each row made by the real `one`, then given
    back while its file holds the same bytes. What a row says is frozen, so no reader changes it
    for the next; a file changed is parsed again and one that is wrong is refused every time."""

    def __init__(self, real: ModuleType) -> None:
        self._real = real
        self._kept: dict[Path, tuple[bytes, Any]] = {}

    def __getattr__(self, name: str) -> object:
        """Anything else is the module's own, as it stands now."""
        return getattr(self._real, name)

    def rows(self, folder: Path) -> dict[str, Any]:
        """Every row of the folder by its card's id, as `card_rows.rows` gives them."""
        return {path.stem: self._row(path) for path in sorted(folder.glob("*.toml"))}

    def _row(self, path: Path) -> object:
        text = path.read_bytes()  # bounded: one row
        held = self._kept.get(path)
        if held is None or held[0] != text:
            row = self._real.one(path.stem, path.parent)
            says = {k: tuple(v) if isinstance(v, list) else v for k, v in row.says.items()}
            held = (text, dataclasses.replace(row, says=MappingProxyType(says)))
            self._kept[path] = held
        return held[1]


def pytest_collection_finish() -> None:
    """The count of tries reads its cards once, where a collected test loaded it: never loaded
    from here, so a test of the desk alone still loads no lab."""
    tries = sys.modules.get("lab.judge_catalogue_tries")
    if tries is not None and not isinstance(tries.card_rows, RowsOnce):
        tries.card_rows = RowsOnce(tries.card_rows)  # type: ignore[attr-defined]


def over(report: pytest.TestReport, ceiling: float = CEILING) -> str:
    """What is said of a passing call that took longer than the ceiling, else nothing."""
    if report.when != "call" or not report.passed or report.duration <= ceiling:
        return ""
    return (
        f"{report.nodeid} took {report.duration:.1f} s, over the unit test ceiling of "
        f"{ceiling:g} s (BUDGET.json max_seconds_per_unit_test): cut it, never raise it"
    )


def judged(report: pytest.TestReport, ceiling: float = CEILING) -> pytest.TestReport:
    """The report, failed on GitHub when its passing call took longer than the ceiling."""
    if ON_GITHUB and (said := over(report, ceiling)):
        report.outcome = "failed"
        report.longrepr = said
    return report


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport() -> Generator[None, pytest.TestReport, None]:
    """Each test's report, judged against the ceiling."""
    outcome = yield
    judged(outcome.get_result())


def pytest_terminal_summary(terminalreporter: TerminalReporter) -> None:
    """Off GitHub, each passing test over the ceiling is told: its seconds, and red on GitHub."""
    for report in terminalreporter.getreports("passed"):
        if report.nodeid.startswith("tests/unit/") and (said := over(report)):
            terminalreporter.write_line(f"{said} (told on this PC, red on GitHub)")


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_auto_num_workers() -> int | None:
    """Three workers for `-n auto` on the operator's PC, which up to eight builders share: at
    eight each the PC stood at 100% on 25 December and a build took 69 minutes, not 10. On
    GitHub, one runner a job, xdist's own count (None)."""
    return None if os.environ.get("CI") else 3
