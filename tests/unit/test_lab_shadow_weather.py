"""Each shadow account's gain is told apart for rising and falling markets (NORTH_STAR S6)."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import bars as store
from desk.lines import YARDSTICK, Line
from desk.store import Bar
from lab import shadow

TOLD = [date(2026, 12, d) for d in (14, 15, 16)]  #: the accounts' first three days
IN: dict[str, Any] = {"a": type("In", (), {"step": lambda _s, bar, _h: bar.day >= TOLD[0]})}


def _bar(day: date, price: int) -> Bar:
    p = Decimal(price)
    return Bar(day, p, p, p, p, 1000)


def _daily(_home: Path, _line: Line) -> tuple[Bar, ...]:
    """The market: 250 days rising to 14 Dec, then under its 200-day average from the 15th."""
    before = [_bar(TOLD[0] - timedelta(250 - n), 100 + n) for n in range(250)]
    return (*before, _bar(TOLD[0], 351), _bar(TOLD[1], 200), _bar(TOLD[2], 210))


def test_each_shadow_accounts_gain_is_told_apart_for_a_rising_and_a_falling_market(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A day's gain belongs to the market's trend at the close before it, never its own close's."""
    monkeypatch.setattr(store, "daily", _daily)
    monkeypatch.setattr(store, "timed", lambda *_: ())  #: the hourly books hold no bar here
    monkeypatch.setattr(shadow, "LINES", (YARDSTICK,))
    monkeypatch.setattr(shadow, "fifty_rules", lambda: IN)
    said = shadow.run(tmp_path, tmp_path, datetime(2026, 12, 16, 22, tzinfo=UTC))
    (row,) = (line for line in said.splitlines() if line.startswith("a: "))
    got = re.search(r"rising market £(-?[\d.]+), falling market £(-?[\d.]+)", row)
    assert got, f"the row tells no gain by market: {row}"
    (kept,) = shadow.board({YARDSTICK: _daily(tmp_path, YARDSTICK)}, TOLD[0], {}, IN)
    worth = [value for _, value in kept.equity]
    #: the 15th follows a close over the average; the 16th follows the fall under it
    assert Decimal(got[1]) == round(worth[1] - shadow.ACCOUNT, 2), row
    assert Decimal(got[2]) == round(worth[2] - worth[1], 2) > 0, row
    assert f"gain £{kept.gain:.2f}" in row and shadow.SAYS in row, "the rest is as before"


def test_a_fund_without_two_hundred_closes_leaves_the_row_as_before() -> None:
    """Too few closes is not a market: no split is told, rather than a guessed one."""
    short = tuple(_bar(TOLD[0] + timedelta(n), 100 + n) for n in range(3))
    (kept,) = shadow.board({YARDSTICK: short}, TOLD[0], {}, IN)
    assert kept.rising is None and kept.falling is None
    assert "market" not in shadow.render([kept])
