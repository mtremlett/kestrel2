"""A failed order test never reads as the day's order test done, in the morning's pre-flight."""

from __future__ import annotations

import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest
import test_conformance as conf

from desk import command

TUE = date(2026, 11, 17)


def test_a_failed_order_test_is_never_the_days_order_test_done_and_a_clean_one_is(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Monday's only run fails at its stop: Tuesday's pre-flight check of the order test is
    red, naming no run since Monday; a clean run beside it on Monday turns that check green."""
    conf._world(monkeypatch, sells=False)
    assert conf._run(tmp_path, conf.MON, "london") == 1
    with pytest.raises(ValueError, match="conformance run"):
        command._tested(tmp_path / command.ROOT, TUE)
    conf._world(monkeypatch)  # the clean run has an account of its own: a failed one's book stays
    clean = tmp_path / "clean"
    assert conf._run(clean, conf.MON + timedelta(minutes=30), "london") == 0
    for tape in (clean / "conformance").glob("trades-*"):
        shutil.copy(tape, tmp_path / "conformance")
    assert "newest conformance run" in command._tested(tmp_path / command.ROOT, TUE)
