"""A London copy with dividends in is answered only in step with its traded prices (RB-1219)."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.lines import Line
from desk.store import Bar
from lab import card_london


def _bars(count: int, price: int, first: int = 0) -> list[Bar]:
    p = Decimal(price)
    return [Bar(date(2024, 1, 1) + timedelta(n), p, p, p, p, 1) for n in range(first, count)]


class _Door:
    def __init__(self, copy: Sequence[Bar], traded: Sequence[Bar]) -> None:
        self.copy, self.plain = copy, traded

    def __call__(self, _: Line) -> Sequence[Bar]:
        return self.copy

    def traded(self, _: Line) -> Sequence[Bar]:
        return self.plain


def test_a_copy_short_of_days_or_a_hundred_times_out_is_refused_by_name() -> None:
    traded = _bars(30, 80)
    # one day behind, five short, and a copy that starts later are all in step
    for copy in (_bars(29, 79), _bars(25, 79), _bars(30, 79, first=20)):
        assert card_london.bars("VUSA", _Door(copy, traded)) == copy
    for copy, why in (
        (_bars(24, 79), "lacks 6 "),
        (_bars(22, 79), "lacks 8 "),
        (_bars(30, 8000), "ten times"),
        (_bars(30, 1), "ten times"),
    ):
        with pytest.raises(ValueError, match=f"VUSA.*{why}"):
            card_london.bars("VUSA", _Door(copy, traded))
    for plain in ([], _bars(30, 80, first=29)):  # nothing to hold the copy against
        with pytest.raises(ValueError, match="VUSA.*could not tell"):
            card_london.bars("VUSA", _Door(_bars(29, 79), plain))
    # pence for a stretch, then right again: the first day out is named, either way round
    for wrong in (8000, 0):
        copy = _bars(10, 79) + _bars(20, wrong, first=10) + _bars(30, 79, first=20)
        with pytest.raises(ValueError, match="VUSA.*ten times.*2024-01-11"):
            card_london.bars("VUSA", _Door(copy, traded))
