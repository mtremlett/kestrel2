from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from desk.store import Bar
from lab.judge_book import FULL


def _fund(closes: list[int]) -> list[Bar]:
    """A fund's daily bars, each high and low one either side of its close."""
    return [
        Bar(
            date(2020, 1, 1) + timedelta(n),
            Decimal(c),
            Decimal(c + 1),
            Decimal(c - 1),
            Decimal(c),
            0,
        )
        for n, c in enumerate(closes)
    ]


def test_a_catalogue_rule_holds_a_ninth_of_the_account_in_each_fund_it_is_in_and_never_reads_a_later_day() -> (  # noqa: E501 - the card names this check
    None
):
    """The four-week breakout on ten funds: one leaps over its range on day 30 and falls through
    it on day 45, so it is held for a ninth from the first to the day before the second; the
    cash fund makes the same moves and is never held; a day's holding is the same with the later
    days unseen; an unknown rule, and one that needs prices the funds do not give, are refused."""
    from lab import judge_catalogue

    flat, moved = [100] * 60, [100] * 30 + [110] * 15 + [80] * 15
    funds = [_fund(moved if i in (2, 9) else flat) for i in range(10)]
    want = np.zeros((60, 10), dtype=np.int64)
    want[30:45, 2] = FULL // 9
    got = judge_catalogue.decided("donchian_channel_breakout", funds)
    assert got.dtype == np.int64 and np.array_equal(got, want)
    for seen in (30, 31, 45, 46):
        early = judge_catalogue.decided("donchian_channel_breakout", [f[:seen] for f in funds])
        assert np.array_equal(early, want[:seen])
    for name in ("no_such_rule", "mansfield_rs_momentum", "zweig_breadth_thrust", "night_gold"):
        with pytest.raises(ValueError, match=name):
            judge_catalogue.decided(name, funds)
