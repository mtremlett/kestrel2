"""g3323's page: SPY held while the 5-day mean of each day's middle is over the 34-day one."""

from datetime import date, timedelta
from decimal import Decimal
from itertools import accumulate

from desk.store import Bar
from lab import card_rows
from lab.block_own_awesome import AWESOME_BLOCKS

FLAT = [100.0] * 34
WALK = [101.0, 102, 103, 104, 103, 102, 101, 100, 99, 98, 97, 96]  #: the page's own closes

#: each figure less four is one day's move; the days held tell each length of either signal
STEPS = "6604876475382421482411578156538778408016075351333287115871484185838471653423"


def _held(closes: list[float], lows: dict[int, float] | None = None) -> list[int]:
    """The days, the first being 1, after whose close the row is in; each high one over the close,
    each low one under it but those told."""
    bars = []
    for n, close in enumerate(closes, 1):
        price = Decimal(str(close))
        low = Decimal(str((lows or {}).get(n, close - 1)))
        bars.append(Bar(date(2018, 1, 1) + timedelta(n), price, price + 1, low, price, 1000))
    wants = card_rows.one("g3323").asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    return [n for n, share in enumerate(wants, 1) if share]


def test_spy_is_held_while_the_short_mean_of_days_middles_is_over_the_long_one() -> None:
    """The page's cases, the day's middle and not its close, a tie, and the two lengths."""
    assert "g3323" in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the page"
    row = card_rows.one("g3323")
    assert all(list(spot.params) == ["short", "long"] for spot in AWESOME_BLOCKS.values())
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "same_close")
    assert _held([*FLAT, *WALK]) == list(range(35, 44)), "bought on day 35, sold on day 44"
    assert _held([100.0 + n for n in range(36)]) == [34, 35, 36], "no reading before day 34"
    assert _held([100.0] * 60) == [], "level means buy nothing"
    assert _held([*FLAT, *[101.0] * 40]) == list(range(35, 75)), "level means sell nothing"
    assert _held([*FLAT, 101], {35: 97}) == [], "the middle is under, though the close is over"
    late = [*FLAT, 90, 100, 100, 100, 100, 100]
    assert _held(late) == [40], "the fall leaves the five days on day 40"
    walk = [float(close) for close in accumulate((int(step) - 4 for step in STEPS), initial=100)]
    assert _held(walk) == [*range(34, 52), 53, 54, *range(60, 78)]
