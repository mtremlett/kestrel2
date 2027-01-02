"""The fast engine's Connors dip strategies hold the days the rule book's own rules hold."""

import random
from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import cell, grid, grid_search, pooled_run, rulebook, universe


def _bars() -> list[Bar]:
    rng, price, out = random.Random(7), 10_000, []  # noqa: S311 - a made-up series, seeded
    for n in range(700):
        price += rng.randint(-100, 112)
        high, low = price + rng.randint(1, 80), price - rng.randint(1, 80)
        close = Decimal(price) / 100
        day = date(2015, 1, 1) + timedelta(days=n)
        out.append(Bar(day, close, Decimal(high) / 100, Decimal(low) / 100, close, 1000))
    return out


def test_double_seven_and_three_day_high_low_hold_the_same_days_as_the_rule_book() -> None:
    bars = _bars()
    for name, setting in (("connors_double_7", (7, 7)), ("connors_three_day_high_low", (3, 5))):
        assert name in cell.FAMILIES, f"the fast engine cannot run {name}"
        assert grid_search.WHOLE_RANGES.get(name), f"{name} has no whole range"
        enter, stay = cell.FAMILIES[name](grid.prices(bars), [setting])
        rule, inside, held, wanted, fast = rulebook.rule(name)(), False, False, [], []
        for n, bar in enumerate(bars):
            inside = rule.step(bar, inside)
            held = bool(stay[0][n]) if held else bool(enter[0][n])
            wanted.append(inside)
            fast.append(held)
        assert any(wanted) and not all(wanted), name
        assert fast == wanted, name
        said = pooled_run.every(universe.UNIVERSE[:1], lambda _: bars, date(2016, 1, 1), [name])
        assert "not answered" not in said, said
