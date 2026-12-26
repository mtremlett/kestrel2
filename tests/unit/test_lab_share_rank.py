"""Single shares ranked by their gain over a span, from the day's prices alone."""

from __future__ import annotations

from lab.share_rank import ranked


def test_five_shares_rank_by_gain_ties_by_name_and_later_prices_change_nothing() -> None:
    """Over two sessions to day 2: C +50%, then A and B +20% (A by name), E -10%; D too new."""
    closes = {
        "E": [10.0, 9.5, 9.0, 40.0],
        "B": [20.0, 21.0, 24.0, 90.0],
        "A": [10.0, 11.0, 12.0, 5.0],
        "C": [4.0, 5.0, 6.0, 1.0],
        "D": [float("nan"), 8.0, 9.0, 30.0],
    }
    assert ranked(closes, day=2, back=2) == ["C", "A", "B", "E"]
    later = {name: [*bars[:3], 1_000.0, 2_000.0] for name, bars in closes.items()}
    assert ranked(later, day=2, back=2) == ["C", "A", "B", "E"]
    assert ranked(closes, day=1, back=2) == []
