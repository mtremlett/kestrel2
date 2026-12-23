"""The ladder's daily book against the desk's own engine."""

from typing import Any

import numpy as np

from lab import judge_book, judge_parity

_PRICES = [10000, 20000, 20000, 10000, 20000, 10000, 20000, 10000, 20000, 20000, 10000, 20000]


def _planted() -> tuple[Any, ...]:
    """Two lines in whole hundreds of pounds: a buy, a sale, a 2-for-1 split on day 5 (line 1's
    price halves), and a holiday for line 0 on day 3."""
    a = np.array(_PRICES, dtype=np.int64)
    b = np.array([20000] * 5 + [10000] * 7, dtype=np.int64)
    closes = np.stack([a, b], axis=1)
    weights = np.zeros(closes.shape, dtype=np.int64)
    weights[1:8, 0] = 4000
    weights[2:11, 1] = 4000
    sat = np.ones(closes.shape, dtype=np.bool_)
    sat[3, 0] = False
    closes[3, 0] = 1  # junk: a shut market's close is never read
    splits = np.ones(closes.shape, dtype=np.int64)
    splits[5, 1] = 2
    return closes, weights, sat, splits


def test_a_planted_strategys_account_is_the_desk_engines_own_to_the_penny_or_the_day_is_named() -> (
    None
):
    closes, weights, sat, splits = _planted()
    args = (closes, weights, 200_000)
    same = judge_parity.compare(*args, judge_parity.DeskCosts(), sat, splits)
    assert (same.days, same.differing, same.first) == (12, 0, None)
    book = judge_book.run(*args, judge_parity.DeskCosts(), open_=sat, splits=splits)
    assert book.held[4][1] > 0 and book.held[5][1] == 2 * book.held[4][1]  # the split, held through
    assert book.held[2][0] == book.held[3][0] > 0 and book.held[9][0] == 0  # the holiday, the sale
    odd = judge_parity.compare(
        closes + 37 * sat, weights, 200_000, judge_parity.DeskCosts(), sat, splits
    )
    assert odd.agrees  # pence prices: each leg's charges published to the penny, both sides
    free = judge_book.Costs(0, 0, 0)
    left = judge_parity.compare(*args, free, sat, splits)
    assert left.first is not None and left.first.day == 1 and left.differing == 11
    assert left.first.ladder > left.first.desk
    kept = judge_parity.compare(*args, judge_parity.DeskCosts(), sat, splits, desk_charged=False)
    assert kept.first is not None and kept.first.day == 1 and kept.first.desk > kept.first.ladder
    dearer = judge_book.Costs(commission_bp=9)  #: any schedule but the desk's own is named
    assert judge_parity.compare(*args, dearer, sat, splits).first is not None
