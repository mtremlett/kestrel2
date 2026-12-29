"""The FTSE 100 fund with its dividends in, checked on the broker's own prices (RB-640)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as database
from desk import venues
from desk.bars import Source
from desk.lines import TAG, Line
from desk.store import Bar
from lab import universe

DAY = date(2026, 11, 13)
ISF = next(ln for ln in universe.UNIVERSE if (ln.symbol, ln.venue) == ("ISF", "LSE"))
TWIN = replace(ISF, symbol=ISF.symbol + TAG, adjusted=True)
DAYS = venues.sessions("LSE", DAY - timedelta(90), DAY - timedelta(1))
EX = 30  #: the session the dividend of one per cent is paid on


def _bar(day: date, price: Decimal) -> Bar:
    return Bar(day, price, price, price, price, 1000)


def _traded(n: int) -> Decimal:
    """The price as traded: a slow climb that drops by the dividend on its day."""
    return (Decimal(8) + Decimal(n) / 100) * (Decimal("0.99") if n >= EX else 1)


def _adjusted(wrong: int | None = None) -> list[Bar]:
    """The same with the dividend added back; from session `wrong` on it stands three lower."""
    out = []
    for n, day in enumerate(DAYS):
        price = _traded(n) * (1 if n >= EX else Decimal("0.99"))
        out.append(_bar(day, price * (Decimal("0.97") if wrong is not None and n >= wrong else 1)))
    return out


def _archive(answer: list[Bar]) -> Callable[..., tuple[Bar, ...]]:
    def ask(line: Line, _day: date, **_: object) -> tuple[Bar, ...]:
        if (line.symbol, line.venue) == (TWIN.symbol, "LSE"):
            return tuple(answer)
        raise TimeoutError("not this test's line")

    return ask


def _night(root: Path, answer: list[Bar], broker: bool = True) -> str:
    """One night's refresh, the desk holding the broker's own prices of the fund, or none."""
    if broker:
        with database.writing(root / database.LIVE, Source.IBKR) as opened:
            opened.days(ISF, [_bar(day, _traded(n)) for n, day in enumerate(DAYS)])
    ask = _archive(answer)
    return universe.nightly(root, DAY, universe.SP500[:1], ask, whole=ask)


def _kept(root: Path) -> list[Bar]:
    try:
        return list(database.daily(root / database.LIVE, TWIN))
    except (LookupError, FileNotFoundError):
        return []


def test_the_ftse_fund_is_kept_with_its_dividends_only_when_the_brokers_prices_agree(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for others in ("SHARES_ADJUSTED", "REFERENCE_SERIES"):  #: the night's other work, not this
        monkeypatch.setattr(universe, others, ())
    said = _night(tmp_path / "good", _adjusted())
    assert _kept(tmp_path / "good") == _adjusted(), "ISF is never asked with its dividends in"
    assert TWIN.symbol not in said
    # a fall the broker's own prices never had is no dividend: named by its day, nothing kept
    said = _night(tmp_path / "bad", _adjusted(wrong=40))
    assert not _kept(tmp_path / "bad")
    assert TWIN.symbol in said and str(DAYS[40]) in said, said
    # with no price of the broker's to check it on, it is not kept, and that is said
    said = _night(tmp_path / "alone", _adjusted(), broker=False)
    assert not _kept(tmp_path / "alone") and TWIN.symbol in said, said


def test_the_pound_hedged_bond_gilt_and_cash_funds_are_studied_in_pounds_and_never_traded() -> None:
    """RB-517, his 22 Dec: the research list holds the lines the hundred pounds plan needs."""
    from desk.lines import TRADED

    studied = {(line.venue, line.symbol): line.currency for line in universe.UNIVERSE}
    wanted = "AGBP VAGP IGLS IGLT INXG CSH2".split()
    assert {s: studied.get(("LSE", s)) for s in wanted} == dict.fromkeys(wanted, "GBP")
    assert not set(wanted) & {line.symbol for line in TRADED}
