"""A failed order test never reads as the day's order test done, in the morning's pre-flight."""

from __future__ import annotations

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
    ny = (
        tmp_path / "conformance" / "trades-us-20261116-0000.csv"
    )  #: New York's own, so London's is the one asked
    ny.parent.mkdir(parents=True)
    ny.write_text("at,step\n", encoding="utf-8")
    conf._world(monkeypatch, sells=False)
    assert conf._run(tmp_path, conf.MON, "london") == 1
    with pytest.raises(ValueError, match="^there is no conformance run on record in London$"):
        command._tested(tmp_path / command.ROOT, TUE)
    conf._world(monkeypatch)  #: a fresh fake account: the first run's book goes with it
    for book in ("ledger.csv", "stops.csv"):
        (tmp_path / "conformance" / book).unlink()
    assert conf._run(tmp_path, conf.MON + timedelta(minutes=30), "london") == 0
    assert "newest conformance run" in command._tested(tmp_path / command.ROOT, TUE)
