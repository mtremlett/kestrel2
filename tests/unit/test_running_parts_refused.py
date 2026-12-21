"""A cancel the broker refuses after a restart is its own line's fault, never every line's."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_running import MON
from test_running_parts import _Account

from desk import paper, placing, running, running_parts
from desk.paper import Account


def test_a_cancel_refused_after_a_restart_leaves_its_own_line_and_every_other_gets_its_stop_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """XXX and YYY are held, neither under a stop, and a sale of XXX the desk died on still works
    at the broker, which refuses its cancel: YYY's stop goes back, XXX is given none beside a sale
    that may yet fill, and is said not left under its stop, with the order the broker refused."""
    account = _Account(monkeypatch, tmp_path, "")
    sale = replace(
        account._stop("XXX", "1", Decimal(3600)),
        ref="20261113-r-XXX-out",
        number="9",
        kind="MKT",
        level=None,
    )
    monkeypatch.setattr(
        paper, "read", lambda *_: Account(tuple(account.held), (*account.stops, sale))
    )

    def refuse(_broker: placing.Paper, working: Mapping[str, str]) -> dict[str, str]:
        assert sale.ref in working.values()
        raise placing.NotCancelled("its cancel refused: Submitted", refused=[sale.ref])

    monkeypatch.setattr(placing.Paper, "_cancelled", refuse)
    door = paper.Door(paper.DESK)
    broker = placing.Paper(account.listings, tmp_path, lambda: MON, door)
    did, ended = tuple[str, ...](), ""
    try:
        did = running.recover(tmp_path, broker, account.listings, MON.date(), door, lambda: None)
    except placing.NotCancelled as refused:
        ended = str(refused)
    assert not ended, f"one line's refused cancel ended every line's recovery: {ended}"
    assert account.rests() == ["YYY 3 at 3600"], "the other line's stop is back, XXX's is not"
    said = [d for d in did if d.startswith("XXX ")]
    assert len(said) == 1 and running_parts.UNRESTED in said[0] and sale.ref in said[0]
