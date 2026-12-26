"""Contract: French's daily portfolios are kept once, checked as they enter, never traded."""

from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, lines
from lab import french

TOP = "This file was created by CMPT_ME_RETS_DAILY using the CRSP database.\n\n"
FIRST = "  Average Value Weighted Returns -- Daily\n,Lo 30,Med 40,Hi 30\n"
ROWS = (
    "19260701,   -0.10,  -99.99,    0.20\n"
    "19260702,    1.00,  -99.99,    0.50\n"
    "19260706,    2.00,    0.30,   -1.00\n"
    "19260707,   -0.50,    0.10,    0.40\n"
)
SECOND = "\n  Equal Weighted Returns -- Daily\n,Lo 30,Med 40,Hi 30\n19260701, 9.00, 9.00, 9.00\n"
FILE = TOP + FIRST + ROWS + SECOND


def test_french_daily_portfolios_are_kept_once_checked_on_entry_and_never_traded(
    tmp_path: Path,
) -> None:
    """Growth lines from 100 a portfolio, the first table only, checked as they enter."""
    store = tmp_path / "bars.db"
    series = french.daily(FILE)
    assert sorted(series) == ["Hi 30", "Lo 30", "Med 40"]
    low = series["Lo 30"]
    assert [b.day.isoformat() for b in low] == [
        "1926-07-01",
        "1926-07-02",
        "1926-07-06",
        "1926-07-07",
    ]
    assert low[0].close == Decimal("99.9000")  # 100 x (1 - 0.10 / 100), never 9.00
    assert low[1].close == Decimal("100.8990")
    assert [b.day.isoformat() for b in series["Med 40"]][0] == "1926-07-06"  # marks skipped
    kept = french.keep(store, FILE)
    assert kept == 10
    assert french.keep(store, FILE) == 0  # a second run changes nothing
    made = french.lines_of(FILE)
    assert len(bars.daily(store, made[0])) == 4
    assert all(line not in lines.TRADED for line in made)
    assert len(lines.untradable(made)) == len(made)
    for bad, when in (
        (FILE.replace("0.10,    0.40", "-99.99,    0.40"), "1926-07-07"),  # a mark mid-series
        (FILE.replace("19260706", "19260702"), "1926-07-02"),  # a repeated day
        (FILE.replace("19260706", "19260720"), "1926-07-20"),  # a hole of over a week
    ):
        with pytest.raises(ValueError, match=when):
            french.daily(bad)
    fractions = (
        TOP + FIRST + "".join(f"1926070{d}, 0.001{d}, 0.002{d}, -0.001{d}\n" for d in (1, 2, 6, 7))
    )
    with pytest.raises(ValueError, match="fraction"):
        french.daily(fractions)
