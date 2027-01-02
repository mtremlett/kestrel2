"""An incubating buy is held while the incubating side's own figure is blank (RB-1294)."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_buy_hold_week_turn import BLANK, FRIDAY, GOOD, NIL, _sent
from test_paper import _gateway
from test_placing import AT, BUY_IT, _ready


def test_an_incubating_buy_is_held_while_its_own_figure_is_blank(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _ready(tmp_path)
    _gateway(monkeypatch, *[[]] * 12)
    order = replace(BUY_IT, order_id=f"{FRIDAY:%Y%m%d}-inc_breakout-IITU", quantity=1)
    assert _sent(root, AT, order, GOOD) == "goes", "a Friday with the figure"
    before = replace(GOOD, inc=None)
    assert _sent(root, AT, order, before) == "goes", "a record from before the figure was kept"
    assert _sent(root, AT, order, replace(BLANK, own=NIL, zoo=NIL, inc=NIL)) == "goes", "its own"
    unpriced = replace(before, inc_worth=Decimal(5))
    withheld = replace(BLANK, own=NIL, zoo=NIL, inc=None)
    for kept in (unpriced, withheld):
        said = _sent(root, AT, order, kept)
        assert f"{FRIDAY} has no profit figure" in said, f"Monday's incubating buy {said}"
