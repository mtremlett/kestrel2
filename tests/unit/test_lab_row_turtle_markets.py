"""The Turtles' second system on funds of four more of their own markets, the rule unchanged."""

import tomllib
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import card_rows

Shape = tuple[float, float, float, float]  #: open, high, low, close


def _near(close: float) -> Shape:
    """A day opened at its close, its high and low a point from it."""
    return (close, close + 1, close - 1, close)


def _held(name: str, shapes: list[Shape]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), o, high, low, close, 1000)
        for n, shape in enumerate(shapes)
        for o, high, low, close in [[Decimal(str(price)) for price in shape]]
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def _rule(name: str) -> dict[str, object]:
    """All a row's card says but its own name for itself and its fund."""
    said = tomllib.loads((card_rows.CARDS / f"{name}.toml").read_text(encoding="utf-8"))
    return {key: value for key, value in said.items() if key not in ("variant", "lines")}


@pytest.mark.parametrize("fund", ["SLV", "USO", "FXY", "FXF"])
def test_silver_oil_yen_and_franc_are_traded_by_the_turtles_second_system(fund: str) -> None:
    """In over 55 days' high, never level with it; out under 20 days' low or two N down."""
    name = f"T4-2-{fund}"
    assert name in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of this fund"
    row = card_rows.one(name)
    assert (row.lines, row.reads, row.fill) == ((fund,), (fund,), "next_open")
    assert _rule(name) == _rule("T4-2-GLD")  #: the gold row's page, parts, settings and cases
    level, over = [_near(100)] * 55, (100, 101.01, 99.5, 100.5)
    assert _held(name, [*level, over]) == [56]
    assert _held(name, [*level, _near(100)]) == []  #: level with the high
    assert _held(name, [*level[:54], over]) == []  #: 54 days known
    assert _held(name, [*level, over, (100, 101, 99, 100)]) == [56, 57]
    assert _held(name, [*level, over, (100, 101, 98.99, 100)]) == [56]  #: under the 20 days' low
    rise = [_near(100 + n) for n in range(55)]  #: N is 2, day 55's high is 155
    beaten = (155, 156, 154.5, 155.5)
    assert _held(name, [*rise, beaten, (154, 155, 151.01, 154)]) == [56, 57]
    assert _held(name, [*rise, beaten, (154, 155, 151, 154)]) == [56]  #: two N under 155
