from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab.shadow_supertrend import held


def _hours(closes: Sequence[int]) -> list[Bar]:
    day = date(2024, 1, 1)
    return [
        Bar(day + timedelta(k), Decimal(c), Decimal(c + 5), Decimal(c - 5), Decimal(c), 1000)
        for k, c in enumerate(closes)
    ]


def test_a_rise_is_held_by_both_a_fall_by_neither_and_a_bounce_in_a_fall_by_the_plain_flip_alone() -> (  # noqa: E501 the named check
    None
):
    rise = [10000 + 10 * k for k in range(400)]
    fall = [40000 - 50 * k for k in range(400)]
    bounce = fall + [fall[-1] + 400 * j for j in range(1, 9)]
    crash = rise + [rise[-1] - 3000]

    up = held(_hours(rise))
    assert (up.filtered[-1], up.plain[-1]) == (True, True)
    down = held(_hours(fall))
    assert (down.filtered[-1], down.plain[-1]) == (False, False)
    jump = held(_hours(bounce))
    assert (jump.filtered[-1], jump.plain[-1]) == (False, True)
    dropped = held(_hours(crash))
    assert (dropped.filtered[-2], dropped.plain[-2]) == (True, True)
    assert (dropped.filtered[-1], dropped.plain[-1]) == (False, False)
    assert len(up.plain) == len(up.filtered) == len(rise)
    early = held(_hours(bounce[:250]))
    assert (early.filtered, early.plain) == (jump.filtered[:250], jump.plain[:250])
