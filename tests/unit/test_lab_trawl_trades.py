"""A trawl winner's own trades, re-made from its line's stored prices for the new ladder."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.lines import LINES, Line
from desk.store import Bar
from lab import cell, trawl_trades
from lab.cell import Cell
from lab.trawl_board import Winner

AAPL = next(line for line in LINES if line.symbol == "AAPL")
START = date(2020, 1, 1)
#: breakout_20_10 buys on bar 21 and sells on bar 23 (worked out in test_strategy)
SHAPE = [10] * 20 + [10.4, 11, 11, 9.4, 9.4]


def _bars(closes: Sequence[float]) -> tuple[Bar, ...]:
    half, prices = Decimal("0.5"), [Decimal(str(value)) for value in closes]
    return tuple(
        Bar(START + timedelta(n), p, p + half, p - half, p, 1) for n, p in enumerate(prices)
    )


def _winner(line: str) -> Winner:
    return Winner(line, "breakout", "breakout_20_10", ("20", "10"), 2, 40, 0.97, 1.1, "2.1", "1.4")


def test_a_trawl_winners_own_trades_are_made_from_its_lines_stored_prices_as_its_cell_made_them() -> (  # noqa: E501 the named check
    None
):
    bars = _bars(SHAPE)
    read: dict[Line, Sequence[Bar]] = {AAPL: bars}
    won = _winner(f"{AAPL.symbol}.{AAPL.venue}")

    made = trawl_trades.trades(won, (AAPL,), read.__getitem__)

    whole = Cell("breakout_20_10", AAPL, bars[0].day, bars[-1].day)
    assert made == cell.run(whole, bars).trades
    assert made, "the planted rise must give the winner a trade"
    with pytest.raises(ValueError, match="NOPE.LSE"):
        trawl_trades.trades(_winner("NOPE.LSE"), (AAPL,), read.__getitem__)
