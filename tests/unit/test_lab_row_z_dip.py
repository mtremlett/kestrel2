"""The old house code's 60-day z-score dip as three rows, on its page's own worked cases."""

import tomllib
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_z_dip import Z_DIP_BLOCKS

FUNDS = {"g616-SPY": "SPY", "g616-QQQ": "QQQ", "g616-IWM": "IWM"}


def _held(name: str, turns: int, *after: float) -> list[int]:
    """The days, the first being 1, after whose closes the row is in: `turns` days closing at 100
    on the odd ones and 101 on the even, then the closes given."""
    closes = [*(100 + (n + 1) % 2 for n in range(1, turns + 1)), *after]
    return _in_after(name, closes)


def _in_after(name: str, closes: list[float]) -> list[int]:
    """The days after whose closes the row is in, on these closes alone."""
    bars = []
    for n, close in enumerate(closes):
        price = Decimal(str(close))
        bars.append(Bar(date(2019, 1, 1) + timedelta(n), price, price, price, price, 1000))
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_a_fall_through_half_a_deviation_is_bought_and_sold_half_a_deviation_over() -> None:
    """The page's cases A to G on each fund, and a fall out of a flat stretch, which has no z."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"page with no row: {sorted(FUNDS.keys() - names)}"
    assert Z_DIP_BLOCKS.items() <= blocks.BLOCKS.items(), "the buy never joined the list"
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.fill) == ((fund,), "next_open")
        assert _held(name, 120, 100, 101) == [121]  #: A
        assert _held(name, 119, 100, 100, 100) == []  #: B
        assert _held(name, 120, 100.4) == []  #: C
        assert _held(name, 120, 100, 100.6, 101) == [121, 122]  #: D
        assert _held(name, 119) == []  #: E
        assert _held(name, 120, 100, 100.4, 100) == [121, 122, 123]  #: F
        assert _held(name, 120, 100.25) == [121]  #: just past half a deviation under
        assert _held(name, 120, 100.26) == []  #: just short of it
        assert _held(name, 120, 100, 100.74) == [121, 122]  #: just short of half over
        assert _held(name, 120, 100, 100.75) == [121]  #: just past it
        assert _in_after(name, [101.0, 100.0] * 60 + [100.0]) == []  #: crossed on day 120
        assert _in_after(name, [100.0] * 130) == []  #: G
        assert _in_after(name, [100.0] * 120 + [99.0, 99.0]) == []  #: no z the day before


@pytest.mark.parametrize("name", FUNDS)
def test_the_rows_own_cases_fail_when_a_60_or_the_121_moves_by_one(name: str) -> None:
    raw = tomllib.loads((card_rows.CARDS / f"{name}.toml").read_text("utf-8"))
    for part, key in (("entry", "n"), ("exit", "n"), ("filter", "n")):
        for by in (-1, 1):
            params = {**raw["params"], part: {**raw["params"][part]}}
            params[part][key] += by
            with pytest.raises(ValueError, match="case"):
                card_rows.Row.parse(name, {**raw, "params": params})
