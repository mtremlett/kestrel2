"""g506's page: a quarter's gain large for its risk is held, and sold by a trail from the signal."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_return_over_risk import RETURN_OVER_RISK_BLOCKS, RiskGoneOrUnderAverage

FUNDS = {"g506-SPY": "SPY", "g506-GLD": "GLD", "g506-IEF": "IEF"}  #: each row and its fund


def _path(up: float, down: float, tail: list[float]) -> list[float]:
    """100, then up and down in turn to day 140, then the moves of the tail."""
    closes = [100.0]
    for move in [up if day % 2 == 0 else down for day in range(2, 141)] + tail:
        closes.append(closes[-1] * (1 + move))
    return closes


def _held(name: str, closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; each open the close before."""
    bars = []
    for n, c in enumerate(closes):
        day = date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5)
        opened = Decimal(str(round(closes[n - 1] if n else c, 6)))
        close = Decimal(str(round(c, 6)))
        high = max(opened, close) * 2  #: a high inside a day never moves the trail
        bars.append(Bar(day, opened, high, min(opened, close), close, 1000))
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_the_return_over_risk_rows_hold_what_their_page_works_out() -> None:
    """In from day 121; out by the average, by the trail alone, by the score alone; held through
    a smaller fall; never in on a rise that is small for its swing."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    part = "trail_from_signal"
    assert own_parts()[part] is RETURN_OVER_RISK_BLOCKS[part]
    drift = [-0.02, -0.02, -0.01] + [0.0005] * 55
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.fill) == ((fund,), "next_open")
        assert _held(name, _path(0.006, -0.003, [-0.05])) == list(range(121, 141))
        assert _held(name, _path(0.012, -0.006, [-0.065])) == list(range(121, 141))
        assert _held(name, _path(0.012, -0.006, [-0.055])) == list(range(121, 142))
        assert _held(name, _path(0.021, -0.018, [])) == []
        assert _held(name, _path(0.012, -0.006, drift)) == list(range(121, 195))
    sale = RiskGoneOrUnderAverage(63, 60, 50, Decimal(0))  #: 50 closes are too few for a score
    bars = [Bar(date(2018, 1, 8), c, c, c, c, 1) for c in [Decimal(100)] * 49 + [Decimal(99)]]
    assert [sale.see(bar, True) for bar in bars] == [False] * 49 + [True]
