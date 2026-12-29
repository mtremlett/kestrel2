"""RB-1122: the trade manager sells its part when the price reaches a set gain on the buy."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import share_exits

Row = tuple[str, str, str, str]  #: open, high, low, close
#: the fourth day closes over the three highs before it: the fifth buys at 100, its stop 95
BASE: list[Row] = [
    ("94", "95", "93", "94"),
    ("95", "96", "94", "95"),
    ("96", "97", "95", "96"),
    ("97", "100", "95", "99"),
]
CALM: Row = ("99", "104", "98", "103")  #: the buy's day
NEAR: Row = ("103", "114.99", "102", "114")  #: a cent short of the gain, closing far over the buy
BOUGHT = "ZZZ bought 2024-03-08 at 100, stop 95, 20 shares"
#: each case's days after the base, and every line told after the buy, worked by hand
CASES: dict[str, tuple[list[Row], list[str]]] = {
    "reached": (
        [CALM, NEAR, ("114", "116", "113", "114"), ("112", "113", "99", "101")],
        [
            "ZZZ sold 2024-03-10 at 115.00, 5 shares (part)",
            "ZZZ sold 2024-03-11 at 100, 15 shares (stop)",
            "ZZZ made 75.00",
        ],
    ),
    "opened over it": (
        [CALM, ("118", "120", "117", "119"), ("112", "113", "99", "101")],
        [
            "ZZZ sold 2024-03-09 at 118, 5 shares (part)",
            "ZZZ sold 2024-03-10 at 100, 15 shares (stop)",
            "ZZZ made 90",
        ],
    ),
    "never reached": ([CALM, NEAR, NEAR], ["ZZZ still held, 20 shares", "ZZZ made 0"]),
    "stop and gain in one day": (
        [CALM, ("103", "116", "94", "114")],
        ["ZZZ sold 2024-03-09 at 95, 20 shares (stop)", "ZZZ made -100"],
    ),
    "reached on the buy's day": (
        [("99", "116", "98", "114"), NEAR],
        ["ZZZ still held, 20 shares", "ZZZ made 0"],
    ),
}


def _bars(rows: list[Row]) -> list[Bar]:
    """A bar a day from the fourth of March."""
    first = date(2024, 3, 4)
    return [
        Bar(first + timedelta(n), Decimal(o), Decimal(h), Decimal(low), Decimal(c), 1000)
        for n, (o, h, low, c) in enumerate(rows)
    ]


def _door(rows: list[Row]) -> Callable[[str], list[Bar]]:
    """The base days and then these, whatever the symbol."""
    return lambda _symbol: _bars([*BASE, *rows])


def test_a_quarter_is_sold_when_the_price_first_reaches_fifteen_per_cent_over_the_buy(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """100 pounds at risk over a gap of 5 is 20 shares; a quarter goes at 115, the rest is held to
    the price paid, a two-day average trailing it. No part goes before the plan's first session."""
    words = ["ZZZ", "3", "0.08", "100", "0.25", "1", "2", "0.15"]
    late = [*words[:5], "3", *words[6:]]  #: the first session is the third: the second sells none
    early = [CALM, ("114", "116", "113", "114")]
    runs = [(words, rows, wants) for rows, wants in CASES.values()]
    runs.append((late, early, ["ZZZ still held, 20 shares", "ZZZ made 0"]))
    for said, rows, wants in runs:
        assert share_exits.main(said, _door(rows)) == 0, rows
        told = capsys.readouterr().out.splitlines()
        made = [line.removesuffix(" pounds before costs") for line in told]
        assert made[: 1 + len(wants)] == [BOUGHT, *wants], rows
