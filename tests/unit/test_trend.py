"""trend: no new buy in a line under its own 200-day average, nor while its venue's index line
is under its own; each refusal says why. Above both, the buy stands (R-RUNNER-544)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from desk import trend
from desk.halt import Blocker
from desk.lines import Line
from desk.store import Bar

UP = [100 + i for i in range(200)]
DOWN = UP[::-1]


def _bars(closes: list[int]) -> tuple[Bar, ...]:
    return tuple(
        Bar(date(2024, 1, 1) + timedelta(i), (d := Decimal(c)), d, d, d, 10**7)
        for i, c in enumerate(closes)
    )


def test_a_line_or_an_index_under_its_200_day_average_refuses_the_buy_and_says_why() -> None:
    line = Line("XYZ", "LSE", "GBP", 1)
    for own, index, why in (
        (DOWN, UP, "XYZ closed under its 200-day average"),
        (UP, DOWN, "ISF, the LSE index line, closed under its 200-day average"),
        (UP, UP, None),
        (DOWN[:50], DOWN[:50], None),  #: too young to judge: the buy stands
    ):
        no = trend.refusal("o-1", line, _bars(own), {"ISF": _bars(index)})
        assert (no and no[1], no and str(why) in no[0]) == (
            (Blocker.GATE, True) if why else (None, None)
        )
