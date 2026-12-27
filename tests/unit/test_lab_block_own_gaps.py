"""Two up gaps left unfilled at a 50-day high (page g2066), as a part in a file of its own."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab.block_base import Kind
from lab.block_own import own_parts
from lab.block_own_gaps import GAPS_BLOCKS

Shape = tuple[float, float, float]  #: high, low, close


def _fires(shapes: list[Shape], holding: bool = False) -> list[int]:
    """The days, the first being 1, the part fires on, at the page's 50 days."""
    part = own_parts()["two_unfilled_gaps_at_high"]
    assert part.kind is Kind.ENTRY
    block, fired = part.make(n=50), []
    for n, shape in enumerate(shapes, 1):
        high, low, close = (Decimal(str(x)) for x in shape)
        bar = Bar(date(2020, 1, 1) + timedelta(n), close, high, low, close, 1000)
        fired += [n] if block.see(bar, holding) else []
    return fired


def test_two_unfilled_gaps_at_a_high_fire_on_the_day_their_page_names() -> None:
    """The page's case, and each of its near misses."""
    name = "two_unfilled_gaps_at_high"
    assert own_parts().get(name) is GAPS_BLOCKS[name], "the walk finds no part saying this signal"
    calm: Shape = (100.5, 99.5, 100)
    one: Shape = (101.7, 100.6, 101.5)
    two: Shape = (102.7, 101.8, 102.5)
    rest: list[Shape] = [(102.9, 102.3, 102.6), (103.1, 102.5, 102.8), (103.3, 102.7, 103)]
    assert _fires([*[calm] * 49, one, two, *rest]) == [51]
    assert _fires([*[calm] * 49, one, two, *rest], holding=True) == []
    assert _fires([*[calm] * 49, one, (102.7, 101.4, 102.5), *rest]) == []
    assert _fires([*[calm] * 49, (101.7, 99.9, 101.5), two, *rest]) == []
    assert _fires([*[calm] * 9, (110.5, 109.5, 110), *[calm] * 39, one, two, *rest]) == []
    assert _fires([*[calm] * 47, one, two, *rest]) == []
