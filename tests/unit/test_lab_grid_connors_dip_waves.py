"""The wave walk tries the two-day RSI and band dips round the rule book's own settings."""

from lab import search_waves


def test_both_dips_are_waves_with_neighbours_round_the_rule_books_setting() -> None:
    for name, book in (("connors_rsi2", (10, 5)), ("connors_percent_b", (20, 3, 80))):
        assert name in search_waves.WAVES, f"the walk never tries {name}"
        assert book in search_waves.settings(name), name
        for values, here in zip(search_waves.GRIDS[name], book, strict=True):
            assert min(values) < here < max(values), (name, values, here)
