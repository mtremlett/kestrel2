"""A ticker's page: the best settings of a family by yearly return after costs (RB-912)."""

from pathlib import Path

import pytest
from test_strategy import _walk

from lab import grid_search, ticker_page
from lab.worlds import YEAR

SETTINGS = ((5, 21), (9, 21), (12, 50), (20, 100), (30, 150))


def test_a_tickers_page_ranks_the_searchs_own_rows_by_yearly_return_with_what_he_asked_beside(
    tmp_path: Path,
) -> None:
    """`best(found, bars, n)` gives the search's n highest yearly returns, highest first, each
    with its fall, trades, share of days held, holding the line's yearly return and the tries;
    `page(family, symbol, best)` shows them, labelled as chosen on their own days."""
    bars = _walk(3, 800)
    found = grid_search.search("ema_cross", bars, SETTINGS, tmp_path / "rows")
    best = ticker_page.best(found, bars, 3)
    figured = [r for r in found.rows if r.yearly is not None]
    ranked = sorted(figured, key=lambda r: r.yearly or 0.0, reverse=True)[:3]
    assert len(best) == 3
    assert [(b.setting, b.stop) for b in best] == [(r.setting, r.stop) for r in ranked]
    last = len(bars) - 1
    hold = float(bars[-1].close) / float(bars[0].open) * (1 - grid_search.LEG) ** 2
    for b, r in zip(best, ranked, strict=True):
        assert (b.yearly, b.fall) == (r.yearly, r.fall)
        assert b.trades == sum(1 for t in r.trades if t[1] is not None)
        days_in = sum((last if sold is None else sold) - bought for bought, sold, *_ in r.trades)
        assert b.held == pytest.approx(days_in / len(bars))
        assert b.holding == pytest.approx(hold ** (YEAR / len(bars)) - 1)
        assert b.tries == found.tried
    text = ticker_page.page("ema_cross", "XYZ", best)
    assert "chosen on its own days" in text
    assert f"best of {found.tried} tries" in text
    for b in best:
        assert f"{b.yearly:.1%}" in text
        assert f"{b.fall:.1%}" in text
