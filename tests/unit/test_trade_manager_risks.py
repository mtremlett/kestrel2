"""RB-1122: parts sold at multiples of the first risk, judged on a close, sold at the next open."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import share_exits

Row = tuple[str, str, str, str]
#: the fourth day closes over the three highs before it: the fifth buys at 104, its stop 100, so
#: one risk over the buy is 108 and two are 112
BASE: list[Row] = [
    ("99", "100", "98", "99"),
    ("100", "101", "99", "100"),
    ("101", "102", "100", "101"),
    ("102", "104", "100", "103"),
    ("103", "106", "102", "103.5"),
]
ONE: Row = ("104", "109", "103", "108")
BOUGHT = "ZZZ bought 2024-03-08 at 104, stop 100, 25 shares"
CASES: dict[str, tuple[list[Row], list[str]]] = {
    "one risk, then two, then the price paid": (
        [
            ONE,
            ("109", "113", "107", "112"),
            ("113", "113", "110", "111"),
            ("111", "112", "103", "105"),
        ],
        [
            "ZZZ sold 2024-03-10 at 109, 10 shares (part)",
            "ZZZ sold 2024-03-11 at 113, 10 shares (part)",
            "ZZZ sold 2024-03-12 at 104, 5 shares (stop)",
            "ZZZ made 140",
        ],
    ),
    "both at one close": (
        [("104", "114", "103", "113"), ("112", "112", "108", "110")],
        [
            "ZZZ sold 2024-03-10 at 112, 10 shares (part)",
            "ZZZ sold 2024-03-10 at 112, 10 shares (part)",
            "ZZZ still held, 5 shares",
            "ZZZ made 160",
        ],
    ),
    "only the high passes": (
        [("104", "109", "103", "107.9"), ("105", "106", "99", "100")],
        ["ZZZ sold 2024-03-10 at 100, 25 shares (stop)", "ZZZ made -100"],
    ),
    "a gap under the stop": (
        [ONE, ("99", "101", "98", "100")],
        ["ZZZ sold 2024-03-10 at 99, 25 shares (stop)", "ZZZ made -125"],
    ),
    "a gap under the price paid": (
        [ONE, ("102", "103", "101", "102")],
        [
            "ZZZ sold 2024-03-10 at 102, 10 shares (part)",
            "ZZZ sold 2024-03-10 at 102, 15 shares (stop)",
            "ZZZ made -50",
        ],
    ),
    "due at the last close": ([ONE], ["ZZZ still held, 25 shares", "ZZZ made 0"]),
}


#: sellable from the third session, so the first close, 130, sells nothing but stays in the average
LATE: list[Row] = [
    ("104", "131", "103", "130"),
    ("120", "121", "107", "108"),
    ("110", "113", "107", "112"),
    ("107", "108", "106", "107"),
]


def _door(rows: Sequence[Row]) -> Callable[[str], list[Bar]]:
    first = date(2024, 3, 4)
    return lambda _symbol: [
        Bar(first + timedelta(k), Decimal(o), Decimal(h), Decimal(low), Decimal(c), 1000)
        for k, (o, h, low, c) in enumerate(rows)
    ]


def test_a_part_is_sold_at_the_open_after_a_close_one_risk_and_two_risks_over_the_buy(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """25 shares, two fifths of them at each of one and two risks; every figure worked by hand."""
    words = ["ZZZ", "3", "0.08", "100", "0.4", "1", "3"]
    for name, (rows, wants) in CASES.items():
        try:
            code = share_exits.main([*words, "1R,2R"], _door([*BASE, *rows]))
        except ArithmeticError as fault:
            pytest.fail(f"multiples of the first risk are not understood: {fault!r}")
        assert code == 0, name
        told = capsys.readouterr().out.splitlines()
        made = [line.removesuffix(" pounds before costs") for line in told]
        assert made[: len(wants) + 1] == [BOUGHT, *wants], name
    assert (
        share_exits.main(
            ["ZZZ", "3", "0.08", "100", "0.4", "3", "3", "1R,2R"], _door([*BASE, *LATE])
        )
        == 0
    )
    late = capsys.readouterr().out
    assert "2024-03-11 at 110, 10 shares (part)" in late
    assert "2024-03-12 at 107, 15 shares (average)" in late
    for odd in ("2R,1R", "0R", "1R,1R", "1.5R", "1R,2"):
        assert share_exits.main([*words, odd], _door([*BASE, ONE])) == 1, odd
        assert "refused" in capsys.readouterr().out, odd
