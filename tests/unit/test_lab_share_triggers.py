"""A single share's breakout days: a close above the look-back's highest high, on a made-up base."""

from __future__ import annotations

import pytest


def test_a_share_breaks_out_only_on_the_day_its_close_tops_the_look_backs_high_and_no_later_bar_moves_it(  # noqa: E501 - the box's named check
) -> None:
    """Forty sessions flat under 10.5; one close of 11 on session 29, a fall after."""
    from lab.share_triggers import breakouts  # the module the card adds

    high, close = [10.5] * 40, [10.0] * 40
    high[29], close[29] = 11.2, 11.0
    for i in range(30, 40):
        high[i], close[i] = 10.4, 9.5
    high[3], close[3] = 12.0, 11.9  # above every high before it, but no full look-back behind it
    assert breakouts(high, close, back=20) == [29]
    wild = [99.0] * 10
    assert [d for d in breakouts(high + wild, close + wild, back=20) if d < 40] == [29]
    with pytest.raises(ValueError, match="look-back 0"):
        breakouts(high, close, back=0)
    with pytest.raises(ValueError, match="40 highs against 39 closes"):
        breakouts(high, close[:-1], back=20)
