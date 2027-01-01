"""g1400's page: the sectors ranked fourth to sixth of nine by one month's return."""

from datetime import date

import numpy as np

from desk import venues
from lab import card_rows

ROW = "g1400"
FUNDS = ("XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY")
START = [100.0] * 9
FIRST = [109.0, 108, 107, 106, 105, 104, 103, 102, 101]  #: the page's A: best to worst as listed
SECOND = [118.81, 116.64, 114.49, 109.18, 111.30, 109.20, 105.06, 103.02, 105.04]  #: its B


def _held(*ends: list[float]) -> dict[str, float]:
    """The share each fund is given after the last of these month ends."""
    days = venues.sessions("US", date(2019, 1, 1), date(2019, 12, 31))
    last = [a for a, b in zip(days, days[1:], strict=False) if a.month != b.month]
    wants = card_rows.one(ROW).decide(np.array(ends), tuple(last[: len(ends)]))[-1]
    return {fund: round(float(w), 6) for fund, w in zip(FUNDS, wants, strict=True) if w}


def _thirds(*funds: str) -> dict[str, float]:
    return dict.fromkeys(funds, round(1 / 3, 6))


def test_the_fourth_to_sixth_best_sectors_of_the_month_are_held_a_third_each() -> None:
    """The page's own cases A, B and C, and what a wrong number or a missing part would give."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert ROW in names, f"page with no row: {ROW}"
    row = card_rows.one(ROW)
    assert (row.lines, row.reads, row.fill) == (FUNDS, FUNDS, "next_open")
    assert _held(START) == {}, "no earlier month end, no rank"
    assert _held(START, FIRST) == _thirds("XLI", "XLK", "XLP"), "A: not ranks 3 to 5, nor 5 to 7"
    #: over two months the ranks are XLI, XLK, XLP again: one month alone gives these three
    assert _held(START, FIRST, SECOND) == _thirds("XLK", "XLP", "XLY"), "B"
    paid = [96.0 if fund == "XLU" else 100.0 for fund in FUNDS]
    assert _held(paid, FIRST) == _thirds("XLF", "XLI", "XLK"), "C: the dividend counts"
    assert _held(START, [90.0 - n for n in range(9)]) == _thirds("XLI", "XLK", "XLP"), "all fell"
    #: XLK and XLP kept, equal with XLB: the tie goes by the alphabet, never to the fund held
    tied = [105.0, 90, 91, 92, 105 * 1.05, 104 * 1.05, 110, 111, 112]
    tied[0] = 109 * 1.05
    assert _held(START, FIRST, tied) == _thirds("XLB", "XLK", "XLP")
    tied[8] = 101 * 1.05  #: four alike for ranks 3 to 6: the last three by the alphabet
    assert _held(START, FIRST, tied) == _thirds("XLK", "XLP", "XLY")
