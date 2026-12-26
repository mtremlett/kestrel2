"""RB-859: an answer judged on shares alive today names its missing companies and earns no trial."""

from __future__ import annotations

import pytest

from lab import share_holes
from lab.share_holes import Year, bound, sentence

NAMED = ("A", "B", "C", "D", "E", "F", "G", "H", "I", "J")


def test_an_answer_on_shares_alive_today_names_its_holes_charges_each_a_full_stop_and_earns_no_trial(  # noqa: E501 - the card names this check
) -> None:
    """Three of ten named companies have no prices: each is charged a full 1% stop on its two
    trades a year, so a 12% gain is bounded at 6%, and the answer earns no paper trial."""
    got = share_holes.holes(NAMED, ("A", "B", "D", "E", "G", "H", "I"))
    assert got.missing == ("C", "F", "J")
    assert got.of == len(NAMED)
    assert got.bound(gain=0.12, trades_a_name=2.0, stop=0.01) == pytest.approx(0.06)
    said = got.words(gain=0.12, trades_a_name=2.0, stop=0.01)
    assert "shares that still trade today" in said and "C, F, J" in said
    assert "3 of 10" in said and "12.00%" in said and "6.00%" in said
    assert not got.earns_trial
    whole = share_holes.holes(NAMED, NAMED)
    assert whole.missing == () and whole.earns_trial
    assert whole.bound(gain=0.12, trades_a_name=2.0, stop=0.01) == pytest.approx(0.12)
    with pytest.raises(ValueError, match="ZZ"):
        share_holes.holes(NAMED, ("A", "ZZ"))


def test_three_of_ten_names_missing_are_told_and_each_is_charged_a_full_stop() -> None:
    """Three missing names, two trades each at the priced names' rate, a 1% stop: six points off."""
    years = [
        Year(gain=0.10, priced=7, missing=3, trades=14),
        Year(gain=0.05, priced=10, missing=0, trades=20),
    ]
    assert bound(years, risk=0.01) == pytest.approx(0.09)
    said = sentence(missing=3, named=10, gain=0.15, bound=0.09)
    assert "3 of 10" in said and "still trade today" in said
    assert "15.0%" in said and "9.0%" in said
    with pytest.raises(ValueError, match="no priced names"):
        bound([Year(gain=0.0, priced=0, missing=4, trades=0)], risk=0.01)
