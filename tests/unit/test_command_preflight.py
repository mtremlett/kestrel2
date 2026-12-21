"""The morning pre-flight's own tests, beside the command's."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest
from test_command import MON

from desk import clearance, command, paper, running_parts
from desk.clearance import Check


def test_the_preflight_cancels_what_an_order_test_left_resting_before_it_reads_the_account(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """18 Dec 20:53: the US order test lost its link and left a buy limit and a sell stop for 1 MU
    under its own client; the step's own clear-up cancels them first, and the pre-flight too."""
    resting = [
        f"MU: an order resting at the broker to BUY 1, {clearance.NOT_OURS}",
        f"MU: an order resting at the broker to SELL 1, {clearance.NOT_OURS}",
    ]
    cancelled = ["MU: BUY 1 LMT cancelled (client 17)", "MU: SELL 1 STP cancelled (client 17)"]
    seen: list[str] = []

    def leftovers(_root: Path, _now: datetime) -> list[str]:
        seen.append("cancelled")
        resting.clear()
        return cancelled

    def check(*_: object) -> Check:
        seen.append("checked")
        return Check(MON, tuple(resting))

    monkeypatch.setattr(running_parts, "order_test_leftovers", leftovers)
    monkeypatch.setattr(clearance, "check", check)
    said = command._account(tmp_path, MON, paper.Door(paper.DESK))
    assert seen == ["cancelled", "checked"], "the account was read before the leftovers went"
    assert said.startswith("it is the desk's book"), said
    assert all(c in said for c in cancelled), said
