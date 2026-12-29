"""g1373's page: the 50-day volume-weighted average crossing the 70-day plain one, on QQQ."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_vwma import VWMA_BLOCKS


def _held(closes: list[float], volumes: list[int]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; the page's bar shapes."""
    bars = []
    for n, (c, v) in enumerate(zip(closes, volumes, strict=True)):
        o, d = Decimal(str(closes[n - 1] if n else c)), Decimal(str(c))
        day = date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5)
        bars.append(Bar(day, o, max(o, d + 1), min(o, d - 1), d, v))
    wants = card_rows.one("g1373").asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_the_vwma_row_holds_from_the_cross_up_to_the_cross_down_its_page_works_out() -> None:
    """The page's heavy-volume swing, its late spike, and its steady rise."""
    assert VWMA_BLOCKS.keys() <= own_parts().keys(), "the one list says no vwma signal"
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert "g1373" in names, "the page g1373 has no row"
    assert (card_rows.one("g1373").lines, card_rows.one("g1373").fill) == (("QQQ",), "next_open")
    swing = [100.0] * 80 + [101.0, 99.0] * 10 + [100.0] * 50
    assert _held(swing, [3000 if c == 101 else 1000 for c in swing]) == list(range(81, 149))
    spike = [100.0] * 71 + [101.0] * 30
    spike[4] = 120.0
    assert _held(spike, [1000] * len(spike)) == list(range(75, 102))
    assert _held([100.0 + n for n in range(90)], [1000] * 90) == []
    assert _held(swing, [0] * len(swing)) == [], "a day with no volume gave a reading"
