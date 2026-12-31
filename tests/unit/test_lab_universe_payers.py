"""A paying London fund's copy is the desk's own price with the archive's dividends in (RB-1215)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, venues
from desk.lines import LINES, TAG, Line
from desk.store import Bar
from lab import universe

DAY = date(2026, 11, 13)
FUND = next(line for line in LINES if (line.symbol, line.venue) == ("IDTL", "LSE"))
TWIN = replace(FUND, symbol=FUND.symbol + TAG, adjusted=True)
DAYS = venues.sessions("LSE", DAY - timedelta(20), DAY - timedelta(1))[-5:]
BROKER = ("100", "100", "99", "99", "99")  #: one is paid out on the third day
ARCHIVE = ("100", "100.3", "99", "99.2", "99")  #: its own closes: a little off on two days
PAID = Decimal("0.99")  #: what the archive's dividend takes off the days before it


def _bars(*closes: Decimal) -> tuple[Bar, ...]:
    return tuple(Bar(day, p, p, p, p, 1000) for day, p in zip(DAYS, closes, strict=True))


def _night(root: Path, factors: tuple[Decimal, ...], gap: str = "") -> tuple[str, tuple[Bar, ...]]:
    """One night: what it said, and the fund's copy with dividends in as then held."""
    plain = [Decimal(p) for p in ARCHIVE]
    full = [p * f for p, f in zip(plain, factors, strict=True)]

    def ask(line: Line, _day: date, **_: object) -> tuple[Bar, ...]:
        if line.venue == "LSE" and line.symbol.removesuffix(TAG) == FUND.symbol:
            if gap == "refused" and not line.adjusted and line.symbol == FUND.symbol:
                raise TimeoutError("no plain prices")
            found = _bars(*(full if line.adjusted else plain))
            return found[1:] if gap == "day" and not line.adjusted else found
        raise TimeoutError("not this test's line")

    with bars.writing(root / bars.LIVE, bars.Source.IBKR) as opened:
        opened.days(FUND, list(_bars(*map(Decimal, BROKER))))
    said = universe.nightly(root, DAY, universe.SP500[:1], ask, whole=ask)
    try:
        return said, tuple(bars.daily(root / bars.LIVE, TWIN))
    except LookupError:
        return said, ()


def test_a_paying_funds_copy_is_the_brokers_price_with_the_archives_dividend_in(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for others in ("FUNDS_ADJUSTED", "SHARES_ADJUSTED", "REFERENCE_SERIES"):
        monkeypatch.setattr(universe, others, ())
    monkeypatch.setattr(universe, "LONDON_ADJUSTED", (TWIN,))
    one = Decimal(1)
    said, kept = _night(tmp_path / "paid", (PAID, PAID, one, one, one))
    assert TWIN.symbol not in said, said
    wanted = [Decimal(p) * f for p, f in zip(BROKER, (PAID, PAID, one, one, one), strict=True)]
    assert [round(bar.close, 6) for bar in kept] == [round(p, 6) for p in wanted]
    # a dividend that takes away, or adds more than a tenth, is still refused and named
    for name, false in (("fall", PAID), ("leap", Decimal("1.2"))):
        said, kept = _night(tmp_path / name, (one, one, one, false, false))
        assert not kept, name
        assert f"{TWIN.symbol} not kept" in said and str(DAYS[3]) in said, said
    # a day the archive does not hold is left out; with no plain prices its own copy is judged
    assert [b.day for b in _night(tmp_path / "day", (one,) * 5, "day")[1]] == list(DAYS[1:])
    said, kept = _night(tmp_path / "refused", (one,) * 5, "refused")
    assert not kept and f"{TWIN.symbol} not kept: moves" in said, said
    assert f"{FUND.symbol}: plain prices refused (TimeoutError: no plain prices)" in said, said
