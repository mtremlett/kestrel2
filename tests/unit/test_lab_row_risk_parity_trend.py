"""g2520's page: five kinds of asset by their calm, each held over its ten-month average alone."""

from datetime import date

import numpy as np
import pytest

from desk import venues
from lab import card_rows

ROW, FUNDS = "g2520", ("SPY", "EEM", "IEF", "DBC", "VNQ")
MOVES = {"SPY": -1, "EEM": -2, "IEF": 4, "DBC": -4, "VNQ": -4}  #: per cent, there and back


def _swings(months: int, **other: list[float]) -> dict[str, list[float]]:
    """Month ends from 100, each fund one way by its move and back again, in turn."""
    made = {f: [100.0 + (x if n % 2 else 0) for n in range(months)] for f, x in MOVES.items()}
    return made | other


def _held(closes: dict[str, list[float]]) -> dict[str, float]:
    """Each fund's share of the account after the last month end, those held alone."""
    days = venues.sessions("US", date(2019, 1, 1), date(2021, 12, 31))
    ends = [a for a, b in zip(days, days[1:], strict=False) if a.month != b.month]
    grid = np.array([closes[fund] for fund in FUNDS]).T
    last = card_rows.one(ROW).decide(grid, tuple(ends[: len(grid)]))[-1].tolist()
    return {fund: share for fund, share in zip(FUNDS, last, strict=True) if share}


def test_five_funds_are_weighed_by_their_calm_and_one_under_its_average_leaves_its_part_in_cash() -> (  # noqa: E501
    None
):
    """The page's made-up months: the parts, the fund under its average, its part never shared out
    among the others, and twelve moves needed."""
    assert ROW in {path.stem for path in card_rows.CARDS.glob("*.toml")}, f"no row: {ROW}"
    row = card_rows.one(ROW)
    assert (row.lines, row.fill, row.says["prices"]) == (FUNDS, "next_open", "with_dividends")
    held = _held(_swings(13))
    ninths = {"SPY": 4 / 9, "EEM": 2 / 9, "DBC": 1 / 9, "VNQ": 1 / 9}
    assert held == pytest.approx(ninths, abs=0.004), "bonds end under their average: in cash"
    assert _held(_swings(12)) == {}, "eleven moves weigh nothing"
    after = _held(_swings(14))  #: a month on, the bonds alone end over their average
    assert after == pytest.approx({"IEF": 1 / 9}, abs=0.004)
    young = [float("nan"), *_swings(13)["DBC"][1:]]
    assert _held(_swings(13, DBC=young)) == {}, "one fund too young holds back all five"
