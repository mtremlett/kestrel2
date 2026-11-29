"""The desk step's one order cap (R-RUNNER-576): every round of a step shares one round list."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from test_running import MON

from desk import bar_rounds, book, clearance, goflat, listing, paper, placing, rounds, running


def test_a_step_hands_one_round_list_to_the_days_the_again_and_the_intraday_rounds(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """London's day round, an again round and an intraday round fall in one step: each is
    handed the same list, so together they send at most paper.MAX_ORDERS and carry the rest."""
    lists: list[list[book.Sent]] = []

    def day_round(*args: Any, step: list[book.Sent] | None = None) -> None:
        lists.append(step if step is not None else args[5])
        lists[-1] += [book.Sent(f"s-{len(lists[-1])}", 0, None, None)] * paper.MAX_ORDERS

    def intraday(_desk: object, _bar: object, _venue: str, _now: datetime, placed: Any) -> None:
        lists.append(placed)

    desk = SimpleNamespace(root=tmp_path, door=None, room=None)
    monkeypatch.setattr(rounds, "_pending", lambda *_a: ["LSE"])
    monkeypatch.setattr(rounds, "_again", lambda *_a: {"US": {"X"}})
    monkeypatch.setattr(rounds, "_round", day_round)
    monkeypatch.setattr(bar_rounds, "_rules", lambda _desk: {"r": 1})
    monkeypatch.setattr(bar_rounds, "_intraday", intraday)
    monkeypatch.setattr(running, "_owed", lambda *_a: [])
    monkeypatch.setattr(clearance, "checks", lambda _root: [])
    monkeypatch.setattr(listing, "kept", lambda *_a: {})
    monkeypatch.setattr(placing, "Paper", lambda *_a, **_k: object())
    monkeypatch.setattr(running, "_collect", lambda *_a: None)
    monkeypatch.setattr(running, "_stand", lambda *_a: None)
    monkeypatch.setattr(running, "_clean", lambda *_a: True)
    monkeypatch.setattr(goflat, "step", lambda *_a: [])
    running._work(desk, MON, None)  # type: ignore[arg-type]
    assert len(lists) == 3 and lists[0] is lists[1] is lists[2]
    assert len(lists[0]) == 2 * paper.MAX_ORDERS  # the intraday round saw both rounds' sends
