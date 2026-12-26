"""pnl: lines with no fresh price this hour are told once, in one notice."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from desk import pnl
from desk.lines import LINES
from desk.pnl import Mood

NOW, FRI = datetime(2026, 11, 16, 14, tzinfo=UTC), date(2026, 11, 13)


def _said(last: dict[str, str]) -> list[str]:
    closes = {"VUAG": Decimal(100), "EQQQ": Decimal(300)}
    now = {symbol: Decimal(price) for symbol, price in last.items()}
    held = {"VUAG": 10, "EQQQ": 4}
    return pnl.report(
        NOW, FRI, LINES, held, [], closes, now, {}, Decimal(1000), Mood.TRADING
    ).splitlines()


def test_lines_with_no_fresh_price_are_told_once_in_one_notice() -> None:
    notices = [line for line in _said({}) if "no fresh price" in line.lower()]
    assert len(notices) == 1, notices
    assert all(word in notices[0] for word in ("VUAG", "EQQQ", "market", "Fri close"))
    priced = _said({"VUAG": "101", "EQQQ": "297"})
    assert not [line for line in priced if "no fresh price" in line.lower()]
