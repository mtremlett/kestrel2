"""The pooled run: a family's written settings, each under his three stops, scored pooled."""

import math
import random
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import history_bars, pooled_run, pooled_sets
from lab.presets import STOP_BLOCKS

START = date(2010, 1, 4)
DAYS, SPLIT_AT, LINES = 1500, 750, 8


def _line(seed: int, drift: float) -> tuple[Bar, ...]:
    """A line of daily bars drifting by `drift` a day with a 1% daily swing, in pence."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable test walk, not a secret
    price, out = 100.0, []
    for n in range(DAYS):
        price *= math.exp(drift + 0.01 * rng.gauss(0.0, 1.0))
        close = Decimal(f"{price:.2f}")
        open_ = Decimal(f"{price * (1 + 0.002 * rng.gauss(0.0, 1.0)):.2f}")
        high = max(close, open_) + Decimal("0.05")
        low = min(close, open_) - Decimal("0.05")
        out.append(Bar(START + timedelta(n), open_, high, low, close, 1000))
    return tuple(out)


def test_a_familys_written_settings_run_pooled_over_every_line_on_the_later_years_with_every_try_told(  # noqa: E501 - the box's named check
) -> None:
    split = START + timedelta(SPLIT_AT)
    tries = len(pooled_sets.chosen("ema_cross")) * len(STOP_BLOCKS)

    rising = {f"UP{i}": _line(i, 0.001) for i in range(LINES)}
    books = pooled_run.books("ema_cross", rising, split)
    assert len(books) == tries
    assert all(rows.shape == (LINES, DAYS - SPLIT_AT) for rows in books.values())
    got = pooled_run.run("ema_cross", rising, split)
    assert got.tries == tries
    assert got.finds, "a trend shared by eight rising lines was not found pooled"

    falling = {f"DN{i}": _line(100 + i, -0.001) for i in range(LINES)}
    assert not pooled_run.run("ema_cross", falling, split).finds

    last = rising["UP3"][-1]
    sealed = {
        **rising,
        "UP3": (*rising["UP3"], replace(last, day=history_bars.SEALED_TO + timedelta(1))),
    }
    with pytest.raises(ValueError, match="UP3"):
        pooled_run.run("ema_cross", sealed, split)
    short = {**rising, "UP5": rising["UP5"][:-10]}
    with pytest.raises(ValueError, match="UP5"):
        pooled_run.run("ema_cross", short, split)
