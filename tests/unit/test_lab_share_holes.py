"""RB-859: an answer judged on shares alive today names its missing companies and earns no trial."""

from __future__ import annotations

import pytest

from lab import share_holes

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
