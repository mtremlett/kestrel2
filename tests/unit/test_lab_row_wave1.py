"""The first wave of researched pages that need no new part: each row runs its page's own cases."""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np

from desk import venues
from desk.store import Bar
from lab import card_rows

SECTORS = ("XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY")


def test_the_sector_currency_and_high_yield_rows_hold_what_their_pages_worked_cases_say() -> None:
    """g81 switches from XLE to XLK; g2444's three funds are held from 26 January to 5 February
    2026, each a row of its own; g2401 holds HYG on days 21 and 22 alone."""
    wanted = {"g81", "g2444-UUP", "g2444-FXE", "g2444-FXY", "g2401"}
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert wanted <= names, f"pages with no row: {sorted(wanted - names)}"

    sectors = card_rows.one("g81")
    assert (sectors.lines, sectors.fill) == (SECTORS, "next_open")
    days = venues.sessions("US", date(2019, 1, 1), date(2020, 2, 28))
    ends = [n for n, day in enumerate(days) if n + 1 == len(days) or days[n + 1].month != day.month]
    closes = np.full((len(days), len(SECTORS)), 100.0)
    for fund, at in (("XLE", (50, 52, 65, 60)), ("XLK", (100, 100, 120, 125))):
        for month, close in zip((0, 1, 12, 13), at, strict=True):
            closes[ends[month], SECTORS.index(fund)] = close
    held = sectors.decide(closes, days)
    assert not held[: ends[12]].any()
    assert held[ends[12]].tolist() == [float(fund == "XLE") for fund in SECTORS]
    assert held[ends[13]].tolist() == [float(fund == "XLK") for fund in SECTORS]

    days = venues.sessions("US", date(2026, 1, 12), date(2026, 2, 13))
    for fund in ("UUP", "FXE", "FXY"):
        row = card_rows.one(f"g2444-{fund}")
        assert (row.lines, row.fill) == ((fund,), "same_close")
        inside = row.decide(np.full((len(days), 1), 100.0), days)[:, 0] > 0
        assert [d for d, on in zip(days, inside, strict=True) if on] == [
            d for d in days if date(2026, 1, 26) <= d < date(2026, 2, 5)
        ]

    row = card_rows.one("g2401")
    assert (row.lines, row.fill) == (("HYG",), "same_close")
    made = [Decimal(c) for c in (*[100] * 20, 101, 102, 99)]
    bars = [Bar(date(2020, 1, 1) + timedelta(n), c, c, c, c, 1000) for n, c in enumerate(made)]
    wants = row.asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    assert wants == [0.0] * 20 + [1.0, 1.0, 0.0]
