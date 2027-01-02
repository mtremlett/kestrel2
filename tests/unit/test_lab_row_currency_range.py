"""g293's page: the 14-day stochastic at 20 and 80, for a market without a trend."""

import tomllib
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import card_rows

Shape = tuple[float, float, float]  #: high, low, close

ROWS = {"g293-FXE": "FXE", "g293-FXF": "FXF", "g293-FXY": "FXY"}  #: each row and its one fund


def _held(name: str, shapes: list[Shape]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = []
    for n, shape in enumerate(shapes):
        high, low, close = (Decimal(str(price)) for price in shape)
        day = date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5)
        bars.append(Bar(day, close, high, low, close, 1000))
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_a_currency_fund_is_bought_in_the_low_fifth_of_its_range_and_sold_in_the_high_fifth() -> (
    None
):
    """The page's rule on finished bars, its near misses, and each row's own cases held to it."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert ROWS.keys() <= names, f"pages with no row: {sorted(ROWS.keys() - names)}"
    for name, fund in ROWS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (fund,), "next_open")
        rule = row.rule
        assert rule and rule.params["exit"] == rule.params["entry"]
        lead: list[Shape] = [(110, 100, 105)] * 13

        def then(*closes: float, start: list[Shape] = lead, of: str = name) -> list[int]:
            """The days held when these closes follow, each bar no wider than its close."""
            return _held(of, [*start, *((close, close, close) for close in closes)])

        assert then(102, 105, 107.9, 108, 105) == [14, 15, 16]
        assert then(102.1, 105) == []
        assert then(102, 103, 101, 110) == [14, 15, 16]
        assert then(102, start=lead[1:]) == []
        assert then(102, start=[(110, 90, 105), *lead]) == [15]
        assert then(102, start=[(110, 90, 105), *lead[1:]]) == []
        assert then(102, 108, start=[(130, 100, 105), *lead[1:]]) == [14]
        assert then(102, 108, start=[lead[0], (130, 100, 105), *lead[2:]]) == [14, 15]
        text = (card_rows.CARDS / f"{name}.toml").read_text("utf-8")  # bounded: one row
        for part in ("entry", "exit"):
            for key, step in (("n", -1), ("n", 1), ("pct", -1), ("pct", 1)):
                moved = tomllib.loads(text)
                moved["params"][part][key] += step
                with pytest.raises(ValueError, match="case"):
                    card_rows.Row.parse(name, moved)
