"""The morning pre-flight clears what an order test left resting, through the desk step's own
clear-up, before it reads the paper account, and names each order it cleared."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from desk import clearance, command, paper

MON = datetime(2026, 12, 21, 7, 15, tzinfo=UTC)


def test_the_preflight_cancels_what_an_order_test_left_resting_before_it_reads_the_account(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Fri 18 Dec 20:53 the US order test lost its link and left a 1 MU buy limit and a 1 MU sell
    stop resting under its own client; the desk's step clears exactly those before its check,
    and the pre-flight read them as not the desk's book. It asks the same clear-up first."""
    asked: list[str] = []
    cleared = ["conf6us2053-MU: buy limit for 1 cancelled", "conf6us2053-MU-stop: stop cancelled"]

    def leftovers(*_: object) -> list[str]:
        asked.append("leftovers")
        return cleared

    def check(*_: object) -> SimpleNamespace:
        asked.append("account")
        return SimpleNamespace(found=())

    monkeypatch.setattr(command, "order_test_leftovers", leftovers)
    monkeypatch.setattr(clearance, "check", check)
    line = command._account(tmp_path, MON, paper.Door(paper.DESK))
    assert asked == ["leftovers", "account"], f"the account was read before the clear-up: {asked}"
    assert line.startswith("it is the desk's book"), line
    assert all(order in line for order in cleared), f"the cleared orders unnamed: {line}"
