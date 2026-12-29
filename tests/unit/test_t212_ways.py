"""RB-1148: the agreed way to move a stop beside one that only trails, on the same prices."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, lines, messenger, t212, t212_watch, venues
from desk.lines import Line
from desk.store import Bar

Shape = tuple[str, str, str, str]  #: a day's open, high, low and close
FLAT: Shape = ("100", "101", "99", "100")  #: its low is the agreed stop, so one R is 1
TOUCH: Shape = ("100.2", "101.5", "100.1", "101.2")  #: reaches one R and not two
DIP: Shape = ("101", "101.1", "99.5", "101")  #: under what was paid, over the first stop


def _bars(after: list[Shape]) -> list[Bar]:
    """Sixty flat days, then the days given."""
    shapes = [FLAT] * 60 + after
    days = list(venues.sessions("LSE", date(2025, 1, 2), date(2025, 12, 31)))[: len(shapes)]
    return [
        Bar(day, Decimal(o), Decimal(h), Decimal(low), Decimal(c), 1000)
        for day, (o, h, low, c) in zip(days, shapes, strict=True)
    ]


def test_each_way_of_moving_a_stop_wins_where_it_should(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command asked with the word tells the comparison; each way is then followed from the
    last flat close, whose agreed stop is 99."""
    run: list[Shape] = [
        (str(n), str(n + 2), str(n - Decimal("0.5")), str(n + 2)) for n in range(101, 131, 2)
    ]
    line, rising = lines.held("LSE", "VUAG"), _bars([TOUCH, DIP, *run])
    short = lines.held("LSE", "ISF")

    def daily(_path: Path, asked: Line) -> list[Bar]:
        return rising if asked == line else rising[:10]

    def account(*_args: object) -> None:
        raise AssertionError("the comparison asks no account and sends no message")

    monkeypatch.setattr(t212_watch, "POLLED_LINES", (line, short))
    monkeypatch.setattr(bars, "daily", daily)
    monkeypatch.setattr(t212, "Client", account)
    monkeypatch.setattr(messenger, "telegram", account)
    assert t212_watch.main(tmp_path, {}, ["COMPARE"]) == 0
    said = capsys.readouterr().out
    assert "before any cost" in said and f"Left out: {short.symbol} (10 daily prices" in said
    assert (
        "agreed way: mean " in said
        and "trailing way: mean " in said
        and "holdings on 1 line" in said
    )

    from desk import t212_ways

    odd = iter(t212_ways.Gains(Decimal(g), Decimal(0)) for g in ("-300", "1", "2"))
    with monkeypatch.context() as patch:
        patch.setattr(t212_ways, "followed", lambda *_: next(odd, None))
        skewed = t212_ways.compared([line], lambda _: rising)
    assert "agreed way: mean -99.000 R; middle holding +1.000 R" in skewed, "one cannot hide"
    assert "neither way is shown better" in skewed
    fall = t212_ways.followed(line, _bars([TOUCH, ("95", "95.5", "94", "95")]), 59)
    assert fall is not None
    assert fall.agreed > fall.trailing, "the third sold at one R is kept"
    assert round(fall.trailing, 6) == -5, "sold at the open, five R under what was paid"
    rise = t212_ways.followed(line, rising, 59)
    assert rise is not None
    assert rise.trailing > rise.agreed, "the trailing stop was never touched"
    assert abs(float(rise.agreed) - 1 / 3) < 1e-6, "a third at one R, the rest at what was paid"
    whole = t212_ways.followed(line, _bars([("100", "103.5", "99.5", "103")]), 59)
    assert whole is not None and round(whole.agreed, 6) == 2, "a third at one, two and three R"
    both = t212_ways.followed(line, _bars([("100", "103.5", "98.5", "103")]), 59)
    assert both is not None and both.agreed == both.trailing == -1, "the stop is asked first"
