"""g622's page: a share fund's first close 1.5 per cent under its 60-day average, held till back."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_under_average import UNDER_AVERAGE_BLOCKS

FUNDS = {"g622-SPY": "SPY", "g622-QQQ": "QQQ", "g622-IWM": "IWM"}  #: each row and its fund


def _held(name: str, told: dict[int, str]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; each close 100 but those
    told."""
    closes = [Decimal(told.get(n, "100")) for n in range(1, 141)]
    days = tuple(date(2018, 1, 1) + timedelta(n) for n in range(1, 141))
    bars = [Bar(day, c, c, c, c, 1000) for day, c in zip(days, closes, strict=True)]
    wants = card_rows.one(name).asked([bars], days)[:, 0].tolist()
    assert set(wants) <= {0.0, 1.0}
    return [n for n, share in enumerate(wants, 1) if share]


def test_the_under_average_row_runs_its_pages_cases() -> None:
    """Each case of the page: the buy, its distance, the first day alone, and the sale."""
    assert UNDER_AVERAGE_BLOCKS.items() <= blocks.BLOCKS.items(), "never joined the one list"
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    stayed = {n: "90" for n in range(111, 131)}
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (fund,), "next_open")
        assert _held(name, {126: "97", 127: "98", 128: "99.9"}) == [126, 127]
        assert _held(name, {126: "98.9"}) == []
        assert _held(name, {126: "98.4503"}) == [], "the average has the day's own close in"
        assert _held(name, {126: "98.4495"}) == [126]
        assert _held(name, stayed) == [], "a fall begun in the first 120 days is no first day"
        assert _held(name, {120: "97"}) == []
        assert _held(name, {121: "97"}) == [121]
        assert _held(name, {126: "93.9", 127: "99.8"}) == [126], "a close on the average sells"
        assert _held(name, {126: "93.9", 127: "99.798"}) == [126, 127]
        assert _held(name, {126: "97", 129: "97"}) == [126, 129], "each fall under is a new buy"
        assert _held(name, {1: "160", 126: "99", 127: "101"}) == [126], "wrong start"
