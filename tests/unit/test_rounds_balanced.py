"""A London round hands the four-line buys its one list: the desk's own orders of it already in."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_running import MON, _desk

from desk import balanced, book, day, restop, rounds

OWN = book.Sent("20261113-rsi2_pullback-IITU", 5, None)  #: the desk's own buy of the round


@pytest.mark.parametrize("switched", [True, False])
def test_the_four_buys_are_capped_with_the_rounds_earlier_orders_and_wait_for_the_switch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, switched: bool
) -> None:
    seen: list[list[book.Sent]] = []
    monkeypatch.setattr(day, "trade", lambda *_, **__: (OWN,))
    monkeypatch.setattr(restop, "move", lambda *_: {})
    monkeypatch.setattr(balanced, "trade", lambda *a: seen.append(list(a[5])))
    desk = _desk(tmp_path)[0]
    if switched:
        (desk.root / balanced.BALANCED_SWITCH).touch()
    rounds._round(desk, None, "LSE", MON)  # type: ignore[arg-type]
    assert seen == ([[OWN]] if switched else [])
