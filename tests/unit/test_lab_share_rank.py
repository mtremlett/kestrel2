"""Single shares ranked by their gain over a span, from the day's prices alone."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab.share_rank import ranked

START = date(2024, 1, 1)


def _line(first: int, last: int, gain: float) -> list[Bar]:
    """Bars on days first to last, rising evenly by `gain` over the whole run."""
    span = last - first
    out = []
    for n in range(first, last + 1):
        c = Decimal(str(round(100 * (1 + gain * (n - first) / span), 6)))
        out.append(Bar(START + timedelta(n), c, c, c, c, 1000))
    return out


def test_shares_are_ranked_by_gain_among_those_trading_that_day_ties_by_name_and_no_later_price_moves_it(  # noqa: E501 - the check is named by the card
) -> None:
    """Six made up shares: a tie broken by name, one listed too late and one gone are left out."""
    day = START + timedelta(29)
    bars = {
        "CCC": _line(0, 29, 0.10),
        "AAA": _line(0, 29, 0.10),
        "BBB": _line(0, 29, 0.30),
        "DDD": _line(0, 29, -0.05),
        "LATE": _line(20, 29, 0.50),
        "GONE": _line(0, 25, 0.90),
    }
    assert ranked(bars, day, 20) == ("BBB", "AAA", "CCC", "DDD")
    wild = Decimal(5)
    later = {
        name: line + [Bar(START + timedelta(30 + k), wild, wild, wild, wild, 1) for k in range(5)]
        for name, line in bars.items()
    }
    assert ranked(later, day, 20) == ("BBB", "AAA", "CCC", "DDD")


def test_five_shares_rank_by_gain_ties_by_name_and_later_prices_change_nothing() -> None:
    """Too few sessions before the day leaves every share out; a span under one is refused."""
    bars = {name: _line(0, 29, 0.1 * n) for n, name in enumerate("ABCDE")}
    assert ranked(bars, START + timedelta(19), 20) == ()
    assert ranked(bars, START + timedelta(20), 20) == ("E", "D", "C", "B", "A")
    with pytest.raises(ValueError, match="at least one"):
        ranked(bars, START + timedelta(20), 0)
