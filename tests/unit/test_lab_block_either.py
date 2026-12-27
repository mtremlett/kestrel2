"""Whichever of two or three exits comes first, by hand: the row leaves on the earliest, and a part
that did not fire is still shown every bar."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab.blocks import BLOCKS
from lab.spec import Spec, SpecRule


def _bar(n: int, close: float | Decimal) -> Bar:
    price = Decimal(str(close))
    return Bar(date(2020, 1, 1) + timedelta(n), price, price, price, price, 1000)


def _turns(closes: Sequence[float | Decimal], leave: str, given: Mapping[str, int]) -> list[int]:
    """The days, the first being 1, whose closes a planted row buys and sells at, by turns: bought
    on any close over its 200-day average, stopped 8 per cent under its highest close."""
    row = {
        "name": "planted",
        "source": "card g688, its own test",
        "entry": "every_close",
        "exit": leave,
        "stop": "trailing_stop",
        "filter": "close_above_average",
        "params": {"exit": given, "stop": {"pct": 8}, "filter": {"n": 200}},
        "cases": [{"bars": [[1, 1, 1]], "wants": [False]}],
    }
    rule, held, turns = SpecRule(Spec.parse(row)), False, []
    for n, close in enumerate(closes):
        was, held = held, rule.step(_bar(n, close), held)
        turns += [n + 1] if was != held else []
    return turns


RISING = [Decimal(100) * Decimal("1.001") ** n for n in range(264)]
FALLING = [100] * 200 + [110] * 5 + [100.9] * 3 + [99] * 3


@pytest.mark.parametrize(
    ("closes", "turns"),
    [
        (RISING, [200, 263, 264]),  #: the card's first case: 63 bars after the buy's signal
        (FALLING, [201, 206, 207, 209]),  #: its second: the 8 per cent, then the average
    ],
)
def test_the_cards_own_test_comes_out_with_the_average_or_the_days_whichever_is_first(
    closes: Sequence[float | Decimal], turns: list[int]
) -> None:
    both = {"average_n": 200, "days_n": 63}
    assert _turns(closes, "close_below_average_or_days_held", both) == turns


def test_neither_exit_alone_gives_the_cards_days() -> None:
    """The rise is never under its average, so the average alone never sells it."""
    assert _turns(RISING, "close_below_average", {"n": 200}) == [200]


def _fires(name: str, closes: Sequence[int], held: str, **params: int) -> str:
    """What a joined exit says after each close, `held` telling the days it is held."""
    block = BLOCKS[name].make(**params)
    days = enumerate(zip(closes, held, strict=True))
    return "".join("1" if block.see(_bar(n, c), h == "1") else "0" for n, (c, h) in days)


def test_the_earliest_of_the_parts_fires_and_every_part_is_shown_every_bar() -> None:
    """An average of two weighs the last close 2/3. Closes 12, 9: 9 is under 10, so day 2 fires on
    the average; the days are counted through it, so day 4, the third held, fires on the days."""
    name, given = "close_under_ema_or_days_held", {"ema_n": 2, "days_n": 3}
    assert _fires(name, [12, 9, 12, 13, 14], "01111", **given) == "01011"
    assert _fires(name, [12, 13, 14, 15, 16], "01101", **given) == "00000", "counted afresh"


def test_three_parts_each_fire_alone() -> None:
    """A plain average of two, an RSI of two over 85, or three days held."""
    name = "close_below_average_or_rsi_over_or_days_held"
    given = {"average_n": 2, "rsi_n": 2, "rsi_pct": 85, "days_n": 3}
    assert _fires(name, [10, 12, 11], "000", **given) == "001", "under the average of 11.5"
    assert _fires(name, [10, 11, 12], "000", **given) == "001", "no loss yet: an RSI of 100"
    #: moves of -1, +1, 0: an RSI of 50, then the same; no close under its average after day 2
    assert _fires(name, [11, 10, 11, 11], "0111", **given) == "0101", "the third day held"


def test_a_joined_exit_takes_each_parts_own_settings_and_no_other() -> None:
    with pytest.raises(ValueError, match="takes parameters \\['average_n', 'days_n'\\]"):
        _turns([1], "close_below_average_or_days_held", {"n": 200})
