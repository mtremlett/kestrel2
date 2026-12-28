"""g2142's page: a regression channel's zone, bought low in it and sold high in it."""

import tomllib
from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows

FUNDS = {"g2142": "SPY"}  #: each row and its one fund


def _held(row: card_rows.Row, closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), p, p, p, p, 1000)
        for n, p in enumerate(Decimal(str(c)) for c in closes)
    ]
    wants = row.asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def _five_days(name: str) -> card_rows.Row:
    """The row with the page's hand settings: 5 days for 40, the buy's wait none, the zone kept."""
    raw = tomllib.loads((card_rows.CARDS / f"{name}.toml").read_text("utf-8"))
    sets = {
        part: got | {"n": 5} | dict.fromkeys(got.keys() & {"wait"}, 0)
        for part, got in raw["params"].items()
    }
    case = {"closes": [100, 100, 100, 101, 101, 100], "wants": [0, 0, 0, 0, 0, 1]}
    return card_rows.Row.parse(name, {**raw, "params": sets, "cases": [case]})


def test_the_channel_zone_buys_and_sells_at_the_levels_its_page_works_out() -> None:
    """The page's own worked cases, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    lead: list[float] = [*range(100, 249)]
    for name, fund in FUNDS.items():
        row, hand = card_rows.one(name), _five_days(name)
        assert (row.lines, row.fill) == ((fund,), "next_open")
        assert _held(row, [*lead, 229, 230, 229, 228, 227]) == []
        assert _held(row, [*lead, 249, 230, 229, 228, 227])[:1] == [151]
        assert _held(row, [*lead[:109], 200, *lead[110:], 249, 240]) == [151]  # 41 back: out
        assert _held(row, [*lead[:110], 200, *lead[111:], 249, 240]) == []  # 40 back: its low in
        assert _held(hand, [100, 100, 100, 101, 101, 100]) == [6]  # under 100.22
        assert _held(hand, [100, 100, 100, 101, 101, 100.3]) == [6]  # a zone of 0.3 would not
        assert _held(hand, [100, 102, 101, 103, 102, 104]) == []  # flat: no order
        bought = [96, 96, 96, 98, 108, 100, 102, 101, 103, 102]  # in on 100, kept
        assert _held(hand, [*bought, 104]) == [*range(6, 11)]  # over 103.76
        assert _held(hand, [*bought, 103.8]) == [*range(6, 11)]  # a zone of 0.3 would keep it
        assert _held(hand, [*bought, 103.6]) == [*range(6, 12)]  # a zone of 0.1 would sell
