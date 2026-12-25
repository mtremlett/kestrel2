"""THE CLOSE TOO NEAR (root-blocker row 596): an order test runs up to its longest run, so none
begins with less than that left before its market closes, a half day's early close too."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from desk import conformance, gateway, paper


def _barred(root: Path, market: str, now: datetime) -> tuple[bool, str] | None:
    return conformance._barred(root, market, now, paper.Door(conformance.CLIENT))


def test_no_order_test_begins_with_less_than_its_longest_run_left_before_the_close(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ready = gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", lambda *_, **__: ready)
    london_half = datetime(2026, 12, 31, 12, 10, tzinfo=UTC)  #: London shuts at 12:30
    new_york_half = datetime(2026, 12, 24, 17, 45, tzinfo=UTC)  #: New York shuts at 18:00 UTC
    for market, late in (("london", london_half), ("us", new_york_half)):
        barred = _barred(tmp_path / market, market, late)
        assert barred is not None, f"{market}: a run began {late:%H:%M} UTC, too near the close"
        assert barred[0] and "close" in barred[1], barred
    assert _barred(tmp_path / "a", "london", london_half.replace(hour=11, minute=55)) is None
    assert _barred(tmp_path / "b", "us", new_york_half.replace(hour=17, minute=25)) is None
    assert _barred(tmp_path / "c", "london", datetime(2026, 12, 22, 11, 0, tzinfo=UTC)) is None
