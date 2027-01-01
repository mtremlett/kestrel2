"""Two Connors rules the desk does not run as printed are told as its own variants."""

from __future__ import annotations

import tomllib

import pytest

from lab import published
from lab.published_epon import EPONYMOUS_PUBLISHED, TESTED, Search
from lab.rulebook import CATALOGUE

BOOK = tomllib.loads(CATALOGUE.read_text("utf-8"))


@pytest.mark.parametrize(
    ("name", "differs", "page", "figures", "entry", "trades"),
    [
        (
            "connors_percent_b",
            ("5 closes and 1 deviation", "20 closes and 2 deviations", "Papers With Backtest"),
            "https://paperswithbacktest.com/strategies/connors-percent-b/",
            ("453", "0.73%"),
            {"n": 20, "pct": 20, "run": 3},
            ((202, 205),),
        ),
        (
            "connors_three_day_high_low",
            ("under its 5-day average", "White"),
            "https://hpetff.s3.amazonaws.com/High_Probability_ETF_Trading_For_All_2.8.pdf",
            ("350", "0.34%", "72.57%"),
            {"n": 3},
            ((202, 203),),
        ),
    ],
)
def test_two_connors_rules_are_told_as_the_desks_own_variants_beside_the_page_that_prints_the_book(
    name: str,
    differs: tuple[str, ...],
    page: str,
    figures: tuple[str, ...],
    entry: dict[str, int],
    trades: tuple[tuple[int, int], ...],
) -> None:
    """RB-1246: a rule that is not the book's is not sourced to it, nor held to its figures."""
    for source in (BOOK[name]["source"], EPONYMOUS_PUBLISHED[name].source):
        assert source.startswith("The desk's own variant, after Connors and Alvarez"), source
        for words in ("the book not opened", "second hand", *differs):
            assert words in source, (words, source)
    record = TESTED[name]
    assert record.found is Search.OTHER and not record.candidate
    assert record.page == page and "20 ETFs" in record.market and "2009" in record.period
    for figure in figures:
        assert figure in record.numbers, (figure, record.numbers)
    assert BOOK[name]["params"]["entry"] == entry
    assert published.proven(name).cases[0].trades == trades
