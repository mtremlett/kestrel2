"""THE SLOWEST UNIT TEST HAS A CEILING (O352, his Mon 7 Dec 'I need the tests to take seconds').

A unit test whose call runs longer than BUDGET.json's max_seconds_per_unit_test fails, naming
its seconds, so a lane's inner loop cannot grow slow unseen. The ceiling is only lowered
(tests/guards/test_workflow.py); its figure lives in BUDGET.json alone.
"""

from __future__ import annotations

import json
from collections.abc import Generator
from pathlib import Path

import pytest

CEILING = float(
    json.loads((Path(__file__).resolve().parents[2] / "BUDGET.json").read_text(encoding="utf-8"))[
        "max_seconds_per_unit_test"
    ]
)


def judged(report: pytest.TestReport, ceiling: float = CEILING) -> pytest.TestReport:
    """The report, failed when its passing call took longer than the ceiling."""
    if report.when == "call" and report.passed and report.duration > ceiling:
        report.outcome = "failed"
        report.longrepr = (
            f"{report.nodeid} took {report.duration:.1f} s, over the unit test ceiling of "
            f"{ceiling:g} s (BUDGET.json max_seconds_per_unit_test): cut it, never raise it"
        )
    return report


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport() -> Generator[None, pytest.TestReport, None]:
    """Each test's report, judged against the ceiling."""
    outcome = yield
    judged(outcome.get_result())
