"""g2328's page: commodity funds ranked by twelve months' return and weighed by their calm."""

from datetime import date
from itertools import pairwise
from statistics import pstdev

import numpy as np
import pytest

from desk import venues
from lab import card_rows

ROW, LINES = "g2328", ("GLD", "SLV", "USO", "UNG")


def _path(swing: float, end: float) -> list[float]:
    """Thirteen month ends from 100: each month up and down by turns, the last month to `end`."""
    ends = [100.0]
    for month in range(11):
        ends.append(ends[-1] * (1 + swing) if month % 2 == 0 else ends[-1] / (1 + swing))
    return [round(price, 4) for price in [*ends, end]]


def _shares(paths: dict[str, list[float]], daily: bool = False) -> dict[str, float]:
    """The share each fund is given after the last of the month ends; `daily` shows it every
    session too, each at 100 but for the month ends."""
    days = venues.sessions("US", date(2019, 1, 1), date(2021, 12, 31))
    ends = [a for a, b in zip(days, days[1:], strict=False) if a.month != b.month]
    ends = ends[: len(paths["GLD"])]
    closes = np.array([paths[fund] for fund in LINES]).T
    if daily:
        days = days[: days.index(ends[-1]) + 2]  #: and one more, for the last month to have ended
        every = np.full((len(days), len(LINES)), 100.0)
        every[[days.index(day) for day in ends]] = closes
        held = card_rows.one(ROW).decide(every, tuple(days))[-1]
    else:
        held = card_rows.one(ROW).decide(closes, tuple(ends))[-1]
    return {fund: float(share) for fund, share in zip(LINES, held, strict=True) if share}


def test_the_two_strongest_commodity_funds_are_held_by_their_calm() -> None:
    """The two best over twelve months, each by one over the swing of its twelve moves."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert ROW in names, f"page with no row: {ROW}"
    row = card_rows.one(ROW)
    assert (row.lines, row.reads, row.fill) == (LINES, LINES, "next_open")
    assert row.says["prices"] == "with_dividends"
    paths = {
        "GLD": _path(0.02, 104),
        "SLV": _path(0.04, 109),
        "USO": _path(0.08, 120),
        "UNG": _path(0.03, 95),
    }
    best = ("SLV", "USO")
    calm = {f: 1 / pstdev([b / a - 1 for a, b in pairwise(p)]) for f, p in paths.items()}
    told = {fund: calm[fund] / sum(calm[f] for f in best) for fund in best}
    assert _shares(paths) == pytest.approx(told, abs=1e-6)
    assert _shares(paths, daily=True) == pytest.approx(told, abs=1e-6)
    assert _shares({fund: path[1:] for fund, path in paths.items()}) == {}
    falls = {fund: _path(0.03, 90 - n) for n, fund in enumerate(LINES)}
    assert _shares(falls).keys() == {"GLD", "SLV"}
    old = paths | {"UNG": [70.0, *_path(0.03, 95)[1:]]}
    assert _shares(old).keys() == {"USO", "UNG"}
