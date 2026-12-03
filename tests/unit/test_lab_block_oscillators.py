"""The oscillator blocks, known answers on hand-made bars: the block and the fast engine fire on
exactly the bars the definition fixes, a value exactly on its level is not beyond it, and a
flat window fires nothing."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import fast, grid
from lab.blocks import BLOCKS

#: n = 3 from bar 2: a flat window, then CCI +100, -50, -50, -100 and z +1.41, -0.71, -0.71, -1.41.
CLOSES = (10, 10, 10, 13, 10, 10, 7)


def _bars(closes: list[int] | tuple[int, ...]) -> list[Bar]:
    """One bar a day from 1 Jan 2020, open, high, low and close all at its close."""
    return [
        Bar(date(2020, 1, 1) + timedelta(n), Decimal(c), Decimal(c), Decimal(c), Decimal(c), 1000)
        for n, c in enumerate(closes)
    ]


BARS = _bars(CLOSES)
BIG = 20_000_000_000_000


@pytest.mark.parametrize(
    ("name", "params", "answer"),
    [
        ("cci_over", {"n": 3, "level": 99}, "0001000"),
        ("cci_over", {"n": 3, "level": 100}, "0000000"),  # exactly on the level
        ("cci_under", {"n": 3, "level": 50}, "0000001"),  # -50 is not under -50
        ("cci_under", {"n": 3, "level": 0}, "0000111"),  # the flat window has no CCI
        ("zscore_over", {"n": 3, "z": Decimal(1)}, "0001000"),
        ("zscore_over", {"n": 3, "z": Decimal("1.5")}, "0000000"),
        ("zscore_under", {"n": 3, "z": Decimal("0.5")}, "0000111"),
        ("zscore_under", {"n": 3, "z": Decimal(1)}, "0000001"),
        ("zscore_under", {"n": 3, "z": Decimal(0)}, "0000111"),  # the flat window has no z
    ],
)
def test_cci_and_zscore_known_answers(
    name: str, params: dict[str, int | Decimal], answer: str
) -> None:
    block = BLOCKS[name].make(**params)
    assert "".join("1" if block.see(bar, False) else "0" for bar in BARS) == answer
    fired = fast.Shared(BARS).fires(name, params).tolist()
    assert "".join("1" if f else "0" for f in fired) == answer


@pytest.mark.parametrize(
    ("name", "params", "closes"),
    [  # n = 400 near 2e13: a true CCI gap of 1 the float sum loses
        ("cci_over", {"n": 400, "level": 0}, [BIG] * 5 + [BIG + 398] + [BIG] * 393 + [BIG + 1]),
        (
            "zscore_over",
            {"n": 5, "z": Decimal(2)},
            [2993482097694547] * 4 + [2993482106674993],
        ),  # z = 2
    ],
)
def test_a_value_the_float_cannot_call_is_refused_never_guessed(
    name: str, params: dict[str, int | Decimal], closes: list[int]
) -> None:
    """Where only the exact block can tell, the fast engine refuses with TooClose."""
    with pytest.raises(grid.TooClose):
        fast.Shared(_bars(closes)).fires(name, params)
