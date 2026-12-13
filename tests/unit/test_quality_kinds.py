"""The kinds of a quality finding: what is asked, told or waited on is read from the kind."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from desk import backfill, quality
from desk.quality_kinds import TREAT, Finding, Kind

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
LATER = NOW + timedelta(hours=1)
MISLEADING = "holds no bar; in its venue's feed; data quality UNKNOWN: broker unreachable"


def test_every_kind_of_finding_says_by_its_kind_whether_it_is_asked_told_or_waited_on() -> None:
    assert set(TREAT) == set(Kind)  # one row for every kind, and no other
    asked = {Kind.GAP, Kind.STALE, Kind.OUTAGE}
    for kind in Kind:
        said = Finding(MISLEADING, kind)  # words that read as other kinds change nothing
        assert quality._wants(said) is (kind in asked)
        assert quality.quiet(said) is (kind is Kind.BROKER_RESTART)
        if kind is Kind.FRESH:
            with pytest.raises(ValueError, match="names no worst"):
                quality.woken(said, frozenset())
            continue
        label = TREAT[kind].label
        assert quality.woken(said, frozenset()) == (label, "opus")
        assert quality.woken(said, frozenset({label})) == (label, "sonnet")
        told = quality.alarm(None, None, False, said, NOW)
        assert (told[2] is None) is (kind is Kind.BROKER_RESTART)
        if told[2]:
            assert told == (NOW, NOW, f"data quality RED: {MISLEADING}")
            assert quality.alarm(NOW, NOW, False, said, LATER)[2] == (
                f"data quality still RED: {MISLEADING}"
            )


def test_the_kind_of_a_finding_is_answered_to_the_job_that_asks_it_for_every_kind() -> None:
    for kind in Kind:  # the job calls `quality.kind(finding)`; the words never change the answer
        assert quality.kind(Finding(MISLEADING, kind)) == TREAT[kind].label


def test_every_kind_of_cell_the_hover_names_says_once_whether_it_is_pulled_and_whether_it_alarms(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(backfill, "_broker", lambda _h, _n: None)
    for kind in Kind:
        said = Finding(MISLEADING, kind)
        monkeypatch.setattr(quality, "monitor", lambda *_a, held=said, **_k: held)
        assert quality.run(tmp_path, NOW) == (0 if kind is Kind.FRESH else 1)
