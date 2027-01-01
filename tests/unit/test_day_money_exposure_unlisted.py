"""The pounds a market holds count every held line: one in no list reads Unrated (RB-1004)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, day_money
from desk.broker import Fill
from desk.lines import LINES, TRADED
from desk.risk import Unrated
from desk.store import Bar

DAY = date(2026, 12, 14)
RATES = {"GBP": Decimal(1), "USD": Decimal("0.8")}


def test_day_money_exposure_reads_a_held_line_in_no_list_as_unrated_never_dropped(
    tmp_path: Path,
) -> None:
    ten = Decimal(10)
    apple = next(x for x in LINES if x.symbol == "AAPL")
    cmod = next(x for x in TRADED if x.symbol == "CMOD")
    assert cmod not in LINES, "the holding's own line, traded and not among the rules' lines"
    bars = {apple: (Bar(DAY, ten, ten, ten, ten, 10**7),)}
    held = (("AAPL", 3), ("CMOD", 4), ("GONE", 5), ("LEFT", 6), ("SOLD", 7), ("SOLD", -7))
    fills = [Fill(f"{n}", f"{n}", s, q, Decimal(50), DAY) for n, (s, q) in enumerate(held)]
    book._record(tmp_path, fills)
    total = day_money.exposure(tmp_path, bars, RATES)
    for symbol in ("GONE", "LEFT"):
        assert isinstance(total.get(symbol), Unrated), f"{symbol} is held and dropped: {total}"
    market = cmod.underlying or cmod.symbol
    assert total.get(market) == 200 * RATES[cmod.currency] * cmod.leverage, f"CMOD: {total}"
    assert total["AAPL"] == 3 * ten * RATES["USD"], "a line with bars counts as it did"
    assert set(total) == {"AAPL", "GONE", "LEFT", market}, "one sold whole counts for nothing"
