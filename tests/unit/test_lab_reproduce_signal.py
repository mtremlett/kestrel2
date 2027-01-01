"""An author who read his signals on one line and held another: filled on the market he held."""

from collections.abc import Sequence
from dataclasses import fields, replace
from datetime import date
from decimal import Decimal

import pytest

from desk import venues
from desk.store import Bar
from lab import ladder_parts, market, reproduce
from lab.reproduce import Figure, Fill, Hand, Measure, Stated
from lab.universe_history import SPX_LINE

DAYS = venues.sessions("US", date(2020, 1, 2), date(2020, 2, 21))
SIGNAL = (*[10] * 20, 11, *[20] * 10, 19, 25, 18, 18)  #: bought on 20 and 32, sold on 31 and 33
MARKET = (*[10] * 21, *[11] * 10, 12, 20, 25, 25)  #: 10 to 12 and 20 to 25


def _bars(closes: Sequence[int]) -> tuple[Bar, ...]:
    """A flat bar a session at each close."""
    prices = [Decimal(close) for close in closes]
    return tuple(Bar(d, c, c, c, c, 1000) for d, c in zip(DAYS, prices, strict=True))


def test_signals_read_on_one_line_are_filled_on_the_market_the_author_held(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two trades, both winners on the market held, one a loser on the signal line."""
    stated = (
        Stated(Measure.TRADES, Decimal(2), Decimal(0)),
        Stated(Measure.WINNERS, Decimal(100), Decimal(0)),
        Stated(Measure.MEAN_GAIN, Decimal("22.5"), Decimal("0.000001")),
        Stated(Measure.NET_POINTS, Decimal(7), Decimal(0)),
    )
    plain = Figure(
        "breakout_20_10",
        "a planted author",
        market.line_for("SPY"),
        DAYS[0],
        DAYS[-1],
        Fill.CLOSE,
        stated,
        Hand.AUTHOR,
    )
    named = {one.name for one in fields(Figure)}
    assert "signal" in named, "a figure cannot name the line its author read his signals from"
    figure = replace(plain, signal=SPX_LINE)
    held, read = _bars(MARKET), _bars(SIGNAL)
    made = reproduce.reproduce(figure, held, signal=read)
    assert made.reproduced, reproduce.said(made)
    assert not reproduce.reproduce(plain, read).reproduced
    moved = (*read[:-1], replace(read[-1], volume=2000))
    assert reproduce.reproduce(figure, held, signal=moved).key != made.key
    with pytest.raises(ValueError, match="signal"):
        reproduce.reproduce(figure, held)
    with pytest.raises(ValueError, match="signal"):
        reproduce.reproduce(plain, held, signal=read)
    with pytest.raises(ValueError, match="session"):
        reproduce.reproduce(figure, held, signal=(*read[:5], *read[6:]))
    with pytest.raises(ValueError, match="warm"):
        replace(figure, warm=SPX_LINE)
    #: the market begins after the first signal to buy: counted only by an author who held it
    late = replace(figure, start=DAYS[21], held=True)
    assert reproduce.reproduce(late, held[21:], signal=read).found[0].measured == 2
    after = reproduce.reproduce(replace(late, held=False), held[21:], signal=read)
    assert after.found[0].measured == 1
    monkeypatch.setattr(reproduce, "FIGURES", (figure,))  #: the ladder's door hands the line's bars
    lines = {figure.line: held, SPX_LINE: read}
    assert ladder_parts._made(figure.strategy, {}, lines.__getitem__) == (made,)
