"""g1338's page in our form: three funds bought over a ten-day channel and sold under it."""

import tomllib
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import card_rows

Day = tuple[float, float, float]  #: high, low, close
FLAT: Day = (101, 99, 100)
CALM: list[Day] = [FLAT] * 25
OVER: Day = (104, 100, 103.5)  #: a close over the upper line, bought at the next open
ROWS = {"g1338-USO": "USO", "g1338-UNG": "UNG", "g1338-FXE": "FXE"}


def _held(name: str, days: list[Day]) -> list[int]:
    """The days, the first being 1, after whose close the row wants its one fund whole."""
    bars, last = [], Decimal(100)
    for n, day in enumerate(days):
        high, low, close = (Decimal(str(price)) for price in day)
        opened = min(high, max(low, last))
        bars.append(Bar(date(2019, 1, 1) + timedelta(n), opened, high, low, close, 1000))
        last = close
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    assert set(wants) <= {0.0, 1.0}
    return [n for n, share in enumerate(wants, 1) if share]


def _slide(fall: float, away: float) -> list[Day]:
    """The buy's day, then 14 closes each `fall` lower, the high and low `away` from each."""
    closes = [103.5 - fall * n for n in range(1, 15)]
    return [*CALM, OVER, *((close + away, close - away, close) for close in closes)]


def test_a_close_over_the_ten_day_channel_buys_and_one_under_it_sells() -> None:
    """The page's cases on each fund, and slides that show the ten, the twenty and the six."""
    stand = {path.stem for path in card_rows.CARDS.glob("g1338-*.toml")}
    assert stand == set(ROWS), "no row of the page"
    for name, fund in ROWS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (fund,), "next_open")
        assert _held(name, [*CALM, (104, 100, 102.3)]) == [], "under the line of 102.41"
        assert _held(name, [*CALM, (104, 100, 102.45)]) == [26]
        assert _held(name, [*CALM, OVER, FLAT, (101, 96, 96.5)]) == [26, 27]
        assert _held(name, [*CALM, OVER, FLAT, (101, 96, 97.95)]) == [26, 27, 28]
        assert _held(name, [*[FLAT] * 19, OVER]) == [], "19 ranges known, too few for the stop"
        assert _held(name, [*[FLAT] * 20, OVER]) == [21]
        wide = [*[FLAT] * 15, (110, 90, 100), *[FLAT] * 9, (104, 100, 102.45)]
        assert _held(name, wide) == [26], "ten days back, past the channel"
        for (fall, away), closes in {(1.5, 5): 9, (2, 5): 7, (1.5, 3): 6}.items():
            assert _held(name, _slide(fall, away)) == list(range(26, 26 + closes))
        raw = tomllib.loads((card_rows.CARDS / f"{name}.toml").read_text("utf-8"))
        for part, key in (("entry", "n"), ("exit", "n"), ("stop", "n"), ("stop", "k")):
            for by in (-1, 1):
                moved = {**raw["params"], part: dict(raw["params"][part])}
                moved[part][key] += by
                with pytest.raises(ValueError, match="case"):
                    card_rows.Row.parse(name, {**raw, "params": moved})
