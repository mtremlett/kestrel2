"""A trawl winner's daily book, made from its own trades on its line's stored closes."""

from datetime import date

import numpy as np
import pytest

from lab import judge, judge_board_crash, judge_book, trawl_books
from lab.cell import Trade


def test_a_trawl_winners_trades_become_its_daily_book_held_from_each_buy_to_its_sale_with_the_named_crashes() -> (  # noqa: E501 - the check is named by the card
    None
):
    days = tuple(
        date.fromisoformat(str(d))
        for d in np.busday_offset(np.datetime64("2006-01-02"), np.arange(1_300), roll="forward")
    )
    closes = (10_000 + np.arange(len(days)) % 7 * 10).astype(np.int64)
    trades = (Trade(days[5], days[9]), Trade(days[600], days[700]), Trade(days[1_200], None))
    market, crashes = trawl_books.market(days, closes, trades)
    held = np.zeros(len(days), dtype=np.int64)
    held[5:9] = held[600:700] = held[1_200:] = judge_book.TAKEN
    assert np.array_equal(market.weights, held[:, None])
    assert np.array_equal(market.closes, closes[:, None])
    again = judge_book.run(closes[:, None], held[:, None], judge.CAPITAL, judge_book.Costs())
    assert market.book.equity == again.equity
    assert crashes == judge_board_crash.named(days)
    with pytest.raises(ValueError, match="2005-12-30"):
        trawl_books.market(days, closes, (Trade(date(2005, 12, 30), days[3]),))
