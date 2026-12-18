"""A round sells the shares the broker holds that no book of the desk's holds (TRD-06)."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_running import MON, _desk

from desk import day, restop, rounds


def test_a_round_sells_shares_the_broker_holds_that_no_book_holds_and_the_day_counts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Every round hands the day its stranger switch, so the shares the book lacks are adopted
    and sold, and the day's book is the broker's again (15-17 Dec: NVDA, VUSA did not count)."""
    seen: list[object] = []

    def trade(*_: object, strangers: object = None, **__: object) -> tuple[()]:
        seen.append(strangers)
        return ()

    monkeypatch.setattr(day, "trade", trade)
    monkeypatch.setattr(restop, "move", lambda *_: {})
    rounds._round(_desk(tmp_path)[0], None, "LSE", MON)  # type: ignore[arg-type]
    assert seen == [True]
