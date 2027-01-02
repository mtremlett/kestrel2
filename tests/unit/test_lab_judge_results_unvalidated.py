"""RB-1270: a pass is told as a pass only from the ladder that stands now, and only once proved."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from lab import judge_counted, judge_results

NOW = datetime(2027, 1, 2, 12, tzinfo=UTC)
GOOD: dict[str, list[object]] = {"luck": [True, 4.5, 3.16], "market": [True, 4.0, 3.0]}
POOR: dict[str, list[object]] = {"luck": [False, 0.5, 3.16], "market": [False, 0.2, 3.0]}


def _told(data: Path, capsys: pytest.CaptureFixture[str]) -> dict[str, str]:
    """The results command's own lines, by the words before the first colon or the count."""
    assert judge_results.main([], data) == 0
    lines = capsys.readouterr().out.splitlines()
    return {line.split(" ")[0].rstrip(":"): line for line in lines}


def test_a_pass_or_trial_reads_unvalidated_until_the_ladder_that_gave_it_is_proved(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    now = judge_counted.mark()
    gain = {"gain": 0.1, "half": 0.05, "holding": 0.05, "beyond": 0.05}
    for name, verdict, rungs, ladder in (
        ("older", "passed", GOOD, "0" * 64),
        ("newer", "passed", GOOD, now),
        ("trial", "paper trial", GOOD, now),
        ("loser", "refused", POOR, now),
    ):
        judge_results.keep(tmp_path, name, verdict, rungs, NOW.date(), ladder, gain)
    judge_counted.keep(tmp_path, now, {}, ["skill passed too seldom"], NOW)

    said = _told(tmp_path, capsys)
    for name, then, why in (
        ("older", "passed", "another ladder"),
        ("newer", "passed", "skill passed too seldom"),
        ("trial", "paper trial", "skill passed too seldom"),
    ):
        assert said[name].startswith(f"{name}: UNVALIDATED"), said[name]
        opening = said[name].split("FAILED ON")[0].lower()
        assert then in opening and why in opening, said[name]
    assert said["loser"].startswith("loser: REFUSED")
    counts = said["RESULTS"].lower()
    assert "3 unvalidated" in counts and "1 refused" in counts
    assert "passed" not in counts and "paper trial" not in counts
    assert said["CANDIDATES"].endswith(": none")

    judge_counted.keep(tmp_path, now, {}, (), NOW)
    said = _told(tmp_path, capsys)
    assert said["newer"].startswith("newer: UNVALIDATED"), "no attack has been tried on it"
    judge_counted.attacked(tmp_path, (), NOW)
    said = _told(tmp_path, capsys)
    assert said["older"].startswith("older: UNVALIDATED")
    assert said["newer"].startswith("newer: PASSED")
    assert said["trial"].startswith("trial: PAPER TRIAL")
    assert "newer" in said["CANDIDATES"] and "older" not in said["CANDIDATES"]
