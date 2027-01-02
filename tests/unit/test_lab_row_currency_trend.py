"""g2943's page: a currency held while its own trend is up."""

from datetime import date

import numpy as np

from desk import venues
from lab import card_rows

FUNDS = {"g2943-FXE": "FXE", "g2943-FXF": "FXF", "g2943-FXY": "FXY", "g2943-UUP": "UUP"}


def _held(name: str, closes: list[float]) -> list[int]:
    """The month ends, the first being 1, after which the row's one fund is held whole."""
    days = venues.sessions("US", date(2019, 1, 1), date(2021, 12, 31))
    ends = [a for a, b in zip(days, days[1:], strict=False) if a.month != b.month]
    shares = card_rows.one(name).decide(np.array([closes]).T, tuple(ends[: len(closes)]))[:, 0]
    assert {float(share) for share in shares} <= {0.0, 1.0}
    return [n for n, share in enumerate(shares, 1) if share]


def test_each_currency_fund_is_held_while_its_month_end_is_over_its_twelve_month_average() -> None:
    """Over the mean of twelve month ends, that one in: held; under it: not; equal: as it was."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    flat = [100.0] * 11
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (fund,), "next_open")
        assert _held(name, [*flat, 101, 99, 101]) == [12, 14]
        assert _held(name, [*flat[1:], 101]) == []
        assert _held(name, [130, *flat[1:], 101, 101]) == [13]
        assert _held(name, [*flat, 101, 1101 / 11, 100]) == [12, 13]
        assert _held(name, [*flat, 100, 100]) == []
