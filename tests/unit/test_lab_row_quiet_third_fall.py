"""g2239's page in our form: SPY bought on a third down day of least volume, sold two days on."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_quiet_third_fall import QUIET_THIRD_FALL_BLOCKS

CLOSES = [100, 101, 102, 103, 104, 105, 106, 107, 106, 105, 104, 105, 106]
VOLUMES = [1000] * 10 + [900] + [1000] * 2


def _with(days: list[int], changed: dict[int, int]) -> list[int]:
    """The page's days with some changed, the first being day 1."""
    return [changed.get(n, was) for n, was in enumerate(days, 1)]


def _held(closes: list[int], volumes: list[int]) -> list[int]:
    """The days, the first being 1, after whose close the row holds its one fund whole."""
    bars = []
    for n, (close, volume) in enumerate(zip(closes, volumes, strict=True)):
        price = Decimal(close)
        bars.append(Bar(date(2024, 1, 1) + timedelta(n), price, price, price, price, volume))
    wants = card_rows.one("g2239").asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    assert set(wants) <= {0.0, 1.0}
    return [n for n, share in enumerate(wants, 1) if share]


def test_a_third_down_day_on_the_least_volume_in_ten_is_bought_for_two_days() -> None:
    """The page's cases 1 to 6, then each fall level, too few days and a day of no volume."""
    assert "g2239" in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the page"
    part = QUIET_THIRD_FALL_BLOCKS["third_fall_on_least_volume"]
    assert blocks.BLOCKS["third_fall_on_least_volume"] == part, "its part never joined the list"
    row = card_rows.one("g2239")
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "same_close")
    assert _held(CLOSES, VOLUMES) == [11, 12]
    assert _held(CLOSES, _with(VOLUMES, {11: 1000})) == []  #: no less than the days before
    assert _held(CLOSES, _with(VOLUMES, {2: 850})) == []
    assert _held(CLOSES, _with(VOLUMES, {2: 900})) == []  #: as little nine days back
    assert _held(CLOSES, _with(VOLUMES, {10: 850})) == []
    assert _held(CLOSES, _with(VOLUMES, {1: 850})) == [11, 12]  #: ten days back is too far
    assert _held(_with(CLOSES, {12: 103, 13: 102}), _with(VOLUMES, {12: 800})) == [11, 12]
    five_down = _with(CLOSES, {6: 107, 7: 106, 8: 105, 9: 104, 10: 103, 11: 102})
    assert _held(five_down, VOLUMES) == []
    assert _held(_with(CLOSES, {9: 107}), VOLUMES) == []  #: two falls alone
    assert _held(_with(CLOSES, {10: 106}), VOLUMES) == []  #: the second level
    assert _held(_with(CLOSES, {11: 105}), VOLUMES) == []  #: the third level
    assert _held(_with(CLOSES, {7: 107}), VOLUMES) == [11, 12]  #: a level day before the three
    assert _held(_with(CLOSES, {7: 108}), VOLUMES) == []  #: four falls
    assert _held(CLOSES, _with(VOLUMES, {11: 0})) == []  #: no volume told
    assert _held(CLOSES[1:], VOLUMES[1:]) == [10, 11]
    assert _held(CLOSES[2:], VOLUMES[2:]) == []  #: nine days known
