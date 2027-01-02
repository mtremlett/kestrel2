"""RB-1122: one trade manager: size from risk, a part sold, the stop to the price paid, a trail."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import share_exits

Row = tuple[str, str, str, str]
#: the fourth day closes over the three highs before it: the fifth buys at 104, its stop 100
BASE: list[Row] = [
    ("99", "100", "98", "99"),
    ("100", "101", "99", "100"),
    ("101", "102", "100", "101"),
    ("102", "104", "100", "103"),
    ("103", "106", "102", "103.5"),
]
RUN: list[Row] = [*BASE, ("104", "108", "103", "107"), ("107", "111", "106", "110")]
TRAILED: list[Row] = [
    *RUN,
    ("110", "112", "108", "111"),
    ("111", "111", "105", "107"),
    ("106", "107", "105", "106"),
]
BOUGHT = "ZZZ bought 2024-03-08 at 104, stop 100, 25 shares"
PART = "ZZZ sold 2024-03-10 at 110, 12 shares (part)"
CASES: dict[str, tuple[list[Row], list[str]]] = {
    "average": (
        TRAILED,
        [BOUGHT, PART, "ZZZ sold 2024-03-13 at 106, 13 shares (average)", "ZZZ made 98"],
    ),
    "price paid": (
        [*RUN, ("110", "110", "103", "105")],
        [BOUGHT, PART, "ZZZ sold 2024-03-11 at 104, 13 shares (stop)", "ZZZ made 72"],
    ),
    "first stop": (
        [*BASE, ("101", "101.5", "99", "100")],
        [BOUGHT, "ZZZ sold 2024-03-09 at 100, 25 shares (stop)", "ZZZ made -100"],
    ),
    "gap": (
        [*BASE, ("98", "101.5", "97", "100")],
        [BOUGHT, "ZZZ sold 2024-03-09 at 98, 25 shares (stop)", "ZZZ made -150"],
    ),
    "part waits": (
        [
            *BASE,
            ("103", "105", "102", "103"),
            ("103", "104.5", "101", "103"),
            ("104", "111", "103", "110"),
            ("110", "110", "103", "105"),
        ],
        [
            BOUGHT,
            "ZZZ sold 2024-03-11 at 110, 12 shares (part)",
            "ZZZ sold 2024-03-12 at 104, 13 shares (stop)",
            "ZZZ made 72",
        ],
    ),
    "still held": (TRAILED[:8], [BOUGHT, PART, "ZZZ still held, 13 shares", "ZZZ made 72"]),
}


def _bars(rows: Sequence[Row]) -> list[Bar]:
    first = date(2024, 3, 4)
    return [
        Bar(first + timedelta(k), Decimal(o), Decimal(h), Decimal(low), Decimal(c), 1000)
        for k, (o, h, low, c) in enumerate(rows)
    ]


def _door(rows: Sequence[Row]) -> Callable[[str], list[Bar]]:
    return lambda _symbol: _bars(rows)


def test_a_share_is_sized_by_risk_sold_in_part_then_trailed_from_the_price_paid(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """100 pounds at risk over a gap of 4 is 25 shares; half sold from session three; a three-day
    average trails the rest. Each case's shares, prices and pounds are worked by hand."""
    for name, (rows, wants) in CASES.items():
        words = ["ZZZ", "3", "0.08", "100", "0.5", "3", "3"]
        assert share_exits.main(words, _door(rows)) == 0
        told = capsys.readouterr().out.splitlines()
        made = [line.removesuffix(" pounds before costs") for line in told]
        assert made[: len(wants)] == wants, name
        assert share_exits.main(words[:3], _door(rows)) == 0
        plain = capsys.readouterr().out
        assert "shares" not in plain and "bought 2024-03-08 at 104, stop 100" in plain, name
    few = ["ZZZ", "3", "0.08", "3", "0.5", "3", "3"]
    assert share_exits.main(few, _door(TRAILED)) == 0
    assert "bought" not in capsys.readouterr().out, "a risk too small for one share is no trade"
    dollars = ["AAPL", "3", "0.08", "100", "0.5", "3", "30"]
    assert share_exits.main(dollars, _door(TRAILED)) == 1
    said = capsys.readouterr().out
    assert "priced in USD" in said and "30 closes" in said, "dollars and a short history are said"
