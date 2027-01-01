"""A researched page names the London gilt fund, which pays: its price with dividends (RB-1219)."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, venues
from desk.lines import TAG, Line
from desk.store import Bar
from lab import card_london, universe

DAY = date(2026, 11, 13)
FUND = next(x for x in universe.UNIVERSE if (x.symbol, x.venue) == ("IGLT", "LSE"))
DAYS = venues.sessions("LSE", DAY - timedelta(20), DAY - timedelta(1))[-5:]
PLAIN = ("10.00", "10.00", "9.95", "9.95", "9.95")  #: a payment leaves on the third day
PAID = ("0.995", "0.995", "1", "1", "1")


def _bars(paid: bool) -> tuple[Bar, ...]:
    closes = [Decimal(p) * Decimal(f if paid else 1) for p, f in zip(PLAIN, PAID, strict=True)]
    return tuple(Bar(day, p, p, p, p, 1000) for day, p in zip(DAYS, closes, strict=True))


def test_the_night_keeps_the_gilt_funds_price_with_its_dividends(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for others in ("FUNDS_ADJUSTED", "SHARES_ADJUSTED", "REFERENCE_SERIES"):
        monkeypatch.setattr(universe, others, ())

    def ask(line: Line, _day: date, **_: object) -> tuple[Bar, ...]:
        if (line.venue, line.symbol.removesuffix(TAG)) == ("LSE", FUND.symbol):
            return _bars(line.adjusted)
        raise TimeoutError("not this test's line")

    with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR) as opened:
        opened.days(FUND, list(_bars(False)))
    universe.nightly(tmp_path, DAY, universe.SP500[:1], ask, whole=ask)
    capsys.readouterr()
    assert card_london.main(["IGLT"], {"KESTREL2_DATA": str(tmp_path)}) == 0
    said = capsys.readouterr().out
    assert "1 of 1 London funds have prices with dividends in" in said, said
