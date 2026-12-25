"""A failed order test never reads as the day's order test done, in the morning's pre-flight."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
import test_conformance as conf

from desk import command, conformance

TUE = date(2026, 11, 17)


def test_a_failed_order_test_is_never_the_days_order_test_done_and_a_clean_one_is(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Monday's only run fails at its stop: Tuesday's pre-flight check of the order test is
    red, naming no run since Monday; a clean run beside it turns that check green."""
    broker = conf._world(monkeypatch, sells=False)
    assert conf._run(tmp_path, conf.MON, "london") == 1
    with pytest.raises(ValueError, match="conformance run"):
        command._tested(tmp_path / command.ROOT, TUE)
    day = conf.MON.date() + timedelta(days=1)
    monkeypatch.setattr(conformance, "_raised", lambda *_: lambda _order: broker.open(day))
    assert conf._run(tmp_path, conf.MON + timedelta(minutes=30), "london") == 0
    assert "newest conformance run" in command._tested(tmp_path / command.ROOT, TUE)
