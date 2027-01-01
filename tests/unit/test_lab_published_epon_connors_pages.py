"""Two Connors rules beside their saved pages: coded as printed, or named as the desk's own."""

import tomllib

from lab.rulebook import CATALOGUE

#: Papers With Backtest, 18 December 2026: 5 closes, under 0.20 three readings running, over 0.80
PAGE_ENTRY = {"n": 5, "pct": 20, "run": 3}


def test_a_connors_rule_that_is_not_as_its_page_prints_it_says_it_is_our_own_variant() -> None:
    """RB-1246: a rule whose settings are not the published ones never claims the book's name."""
    book = tomllib.loads(CATALOGUE.read_text("utf-8"))
    bands, days = book["connors_percent_b"], book["connors_three_day_high_low"]
    if bands["params"]["entry"] != PAGE_ENTRY:
        said = bands["source"]
        for words in ("After Connors", "our own variant", "5 closes and 1 deviation"):
            assert words in said, f"connors_percent_b: {words!r} is not said"
        assert "Papers With Backtest" in said
    if "close_under_average" not in str(days["filter"]):  # White 2012: also under its 5-day average
        said = days["source"]
        for words in ("After Connors", "our own variant", "under its 5-day average"):
            assert words in said, f"connors_three_day_high_low: {words!r} is not said"
        assert "White" in said
