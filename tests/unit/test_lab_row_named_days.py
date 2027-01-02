"""Three pages of named days as rows on SPY: each trades at the closes its page names."""

from datetime import date

import numpy as np

from desk import venues
from lab import card_rows

Trades = list[tuple[date, date]]


def _trades(name: str, first: date, last: date) -> Trades:
    """Each stretch the row holds SPY in: the close it is bought at and the one it is sold at."""
    row = card_rows.one(name)
    assert (row.lines, row.fill) == (("SPY",), "same_close")
    days = venues.sessions("US", first, last)
    on = row.decide(np.full((len(days), 1), 100.0), days)[:, 0] > 0
    turns = [day for n, day in enumerate(days) if on[n] != (n > 0 and on[n - 1])]
    return list(zip(turns[::2], turns[1::2], strict=True))


def test_the_easter_and_election_rows_trade_at_the_closes_their_pages_name() -> None:
    """The Thursday before Good Friday, Easter week, and the six days to an election."""
    wanted = {"g2209", "g2720", "g2677"}
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert wanted <= names, f"pages with no row: {sorted(wanted - names)}"
    cases: list[tuple[str, date, date, Trades]] = [
        ("g2209", date(2021, 3, 1), date(2021, 5, 28), [(date(2021, 3, 31), date(2021, 4, 1))]),
        ("g2209", date(2022, 3, 1), date(2022, 5, 31), [(date(2022, 4, 13), date(2022, 4, 14))]),
        ("g2720", date(2024, 3, 1), date(2024, 5, 31), [(date(2024, 3, 22), date(2024, 3, 28))]),
        ("g2720", date(2026, 3, 2), date(2026, 5, 29), [(date(2026, 3, 27), date(2026, 4, 2))]),
        ("g2677", date(2024, 10, 1), date(2024, 12, 20), [(date(2024, 10, 28), date(2024, 11, 5))]),
        ("g2677", date(2022, 10, 3), date(2022, 12, 20), [(date(2022, 10, 31), date(2022, 11, 8))]),
        ("g2677", date(2023, 1, 3), date(2023, 12, 29), []),
    ]
    for name, first, last, trades in cases:
        assert _trades(name, first, last) == trades, name
