"""The fast engine's two-day RSI and band dips hold the days the rule book's own rules hold."""

from datetime import date

from test_strategy import _walk

from lab import cell, grid, grid_search, pooled_run, rulebook, universe


def test_the_two_day_rsi_and_band_dips_hold_the_rule_books_days_and_are_answered_pooled() -> None:
    bars = _walk(7, 900)
    books = {"connors_rsi2": ((10, 5), (15, 8)), "connors_percent_b": ((20, 3, 80), (10, 2, 70))}
    for name, settings in books.items():
        assert name in cell.FAMILIES, f"the fast engine cannot run {name}"
        assert grid_search.WHOLE_RANGES.get(name), f"{name} has no whole range"
        enter, stay = cell.FAMILIES[name](grid.prices(bars), settings)
        rule, inside, held, wanted, fast = rulebook.rule(name)(), False, False, [], []
        for n, bar in enumerate(bars):
            inside = rule.step(bar, inside)
            held = bool(stay[0][n]) if held else bool(enter[0][n])
            wanted.append(inside)
            fast.append(held)
        assert any(wanted) and not all(wanted), name
        assert fast == wanted, name
        assert (enter[0] != enter[1]).any() or (stay[0] != stay[1]).any(), name
        said = pooled_run.every(universe.UNIVERSE[:1], lambda _: bars, date(2016, 1, 1), [name])
        assert "not answered" not in said, said
