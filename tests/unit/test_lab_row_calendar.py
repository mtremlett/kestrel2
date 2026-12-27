"""Two researched calendar pages as rows: each runs its page's own cases."""

from datetime import date

import numpy as np

from desk import venues
from lab import card_rows


def _months(spy: list[float]) -> list[str]:
    """Fund held after each month's end from January 2020 on, SPY's closes from December 2019."""
    row = card_rows.one("g3043")
    assert (set(row.lines), row.fill) == ({"SPY", "BIL"}, "next_open")
    days = venues.sessions("US", date(2019, 12, 2), date(2021, 3, 31))
    ends = [n for n, d in enumerate(days[:-1]) if days[n + 1].month != d.month] + [len(days) - 1]
    days = days[: ends[len(spy) - 1] + 1]
    closes, at = np.full((len(days), 2), 50.0), list(row.lines).index("SPY")
    for n, end in enumerate(ends[: len(spy)]):
        closes[(ends[n - 1] + 1 if n else 0) : end + 1, at] = spy[n]
    held = row.decide(closes, days)
    return [
        row.lines[int(held[end].argmax())] for end in ends[1 : len(spy)] if held[end].sum() == 1
    ]


def _oil(first: date, last: date) -> list[date]:
    """The first and last session of each stretch USO is held in, flat prices."""
    row = card_rows.one("g2318")
    assert (row.lines, row.fill) == (("USO",), "same_close")
    days = venues.sessions("US", first, last)
    on = row.decide(np.full((len(days), 1), 100.0), days)[:, 0] > 0
    return [d for n, d in enumerate(days) if on[n] != (n > 0 and on[n - 1])]


def test_the_january_and_oil_rows_hold_what_their_pages_cases_say() -> None:
    """g3043: SPY after a January up, bills after one down; g2318: oil from D-5 to D-1."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert names >= {"g3043", "g2318"}, f"pages with no row: {sorted({'g3043', 'g2318'} - names)}"
    up = [100.0, 104, 98, 90, 85, 80, 75, 70, 65, 60, 55, 50, 50, 49, 60]
    down = [100.0, 97, 120, 130, 140, 150, 160, 170, 180, 190, 200, 210, 220, 230, 240]
    assert _months(up) == ["SPY"] * 12 + ["BIL"] * 2
    assert _months(down) == ["BIL"] * 11 + ["SPY"] * 3
    assert _months([99.5, 99.8, 90]) == ["SPY"] * 2
    assert _months([100.0, 100, 120]) == ["BIL"] * 2
    assert _oil(date(2026, 11, 9), date(2026, 12, 4)) == [date(2026, 11, 19), date(2026, 11, 25)]
    assert _oil(date(2026, 12, 7), date(2027, 1, 8)) == [date(2026, 12, 18), date(2026, 12, 31)]
    assert _oil(date(2026, 3, 9), date(2026, 4, 17)) == []
