"""g1518's page: the VIX on one side of its fifty-day average five closes in a row."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_average_run import AVERAGE_RUN_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

ROWS = {
    "g1518-SPY": ("SPY", "^VIX"),
    "g1518-SH": ("SH", "^VIX"),
}  #: each row, its fund and its signal


def _d(price: float) -> Decimal:
    """A price as the store keeps it."""
    return Decimal(str(price))


def _held(name: str, shapes: list[Shape]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), _d(o), _d(h), _d(lo), _d(c), v)
        for n, (o, h, lo, c, v) in enumerate(shapes)
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def _flat(closes: list[float], around: float = 0) -> list[Shape]:
    """Bars opened at their closes, the high and low this far from them."""
    return [(c, round(c + around, 4), round(c - around, 4), c, 1000) for c in closes]


def test_five_closes_of_the_vix_past_its_average_buy_and_five_on_the_other_side_sell() -> None:
    """The page's rule on finished bars in our settings, and its near misses."""
    parts = "vix_calm_run vix_fear_run vix_calm_over vix_fear_over".split()
    assert list(AVERAGE_RUN_BLOCKS) == parts
    assert all([*spot.params] == ["n", "run"] for spot in AVERAGE_RUN_BLOCKS.values())
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert ROWS.keys() <= names, f"pages with no row: {sorted(ROWS.keys() - names)}"
    for name, (fund, signal) in ROWS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (signal,), "next_open")
        rule, calm = row.rule, name == "g1518-SPY"
        assert rule and rule.params["exit"] == rule.params["entry"]

        def then(*closes: float, of: str = name, turned: bool = calm) -> list[int]:
            """The days held; the calm side's closes are the fearful side's taken from 40."""
            return _held(of, _flat([40 - c if turned else c for c in closes]))

        lead = [20.0] * 49
        assert then(*lead, *[21.0] * 8, *[15.0] * 6) == [*range(54, 62)]
        assert then(*lead, *[21.0] * 4, 19, *[21.0] * 4, 19) == []
        held = [*lead, *[21.0] * 5, *[15.0] * 4, 30, *[15.0] * 4, 30]
        assert then(*held) == [*range(54, 65)]
        assert then(38, *lead, *[21.0] * 6) == [55, 56]
        assert then(*lead[:45], *[21.0] * 9) == [54]
        assert then(*[20.0] * 60) == []
