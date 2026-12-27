"""THE SLOWEST UNIT TEST HAS A CEILING (O352, his Mon 7 Dec 'I need the tests to take seconds').

A unit test whose call runs longer than BUDGET.json's max_seconds_per_unit_test fails on GitHub,
naming its seconds, so a lane's inner loop cannot grow slow unseen. On the operator's PC, whose
load can slow any test, it is told and not failed (his 22 Dec, O655). The ceiling is only lowered
(tests/guards/test_workflow.py); its figure lives in BUDGET.json alone.
"""

from __future__ import annotations

import json
import os
from collections.abc import Generator
from pathlib import Path

import pytest
from _pytest.terminal import TerminalReporter

CEILING = float(
    json.loads((Path(__file__).resolve().parents[2] / "BUDGET.json").read_text(encoding="utf-8"))[
        "max_seconds_per_unit_test"
    ]
)


ON_GITHUB = bool(os.environ.get("CI"))  #: read once: a test that unsets CI escapes nothing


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
