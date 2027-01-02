"""The judge answers a London row on its funds' own word of their dividends, or says what waits."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from desk import venues
from desk.lines import POUND, TAG, Line
from desk.store import Bar
from lab import card_freeze, card_rows, judge_board

FIRST, LAST, RAN = date(2021, 1, 4), date(2022, 12, 30), date(2026, 12, 30)
ROW = """card = "reversal/made-up.md"
card_sha256 = "abc"
lines = ["{fund}"]
when = "every_close"
fill = "next_open"
prices = "as_traded"
entry = "close_lowest_of"
exit = "close_highest_of"
stop = "no_stop"
filter = "no_filter"
params = {{ entry = {{ n = 3 }}, exit = {{ n = 3 }} }}

[[cases]]
closes = [10, 9, 8, 9, 10, 11]
wants = [0, 0, 1, 0, 0, 0]
"""


def _flat(day: date, price: Decimal) -> Bar:
    return Bar(day, price, price, price, price, 1000)


def _wave(venue: str, pace: int) -> list[Bar]:
    """A fund's made-up closes on its own exchange's sessions."""
    days = venues.sessions(venue, FIRST, LAST)
    closes = 100 + 10 * np.sin(np.arange(len(days)) / pace)
    return [_flat(d, Decimal(f"{c:.2f}")) for d, c in zip(days, closes, strict=True)]


def _times(bars: Sequence[Bar], share: str) -> list[Bar]:
    """The same bars at a share of their price."""
    return [_flat(bar.day, round(bar.close * Decimal(share), 2)) for bar in bars]


class Door:
    """A made-up store: New York's funds held whole, the London gold and share funds as traded."""

    def __init__(self) -> None:
        spy, shy = _wave("US", 4), _wave("US", 5)
        self.held = {"SPY": spy, "SPY" + TAG: spy, "SHY": shy, "SHY" + TAG: shy}
        self.held |= {"SGLN": _wave("LSE", 6), "ISF": _wave("LSE", 7)}
        self.held[POUND.symbol] = [_flat(bar.day, Decimal("1.25")) for bar in spy]
        months = [date(y, m, 1) for y in (2020, 2021, 2022) for m in range(1, 13)]
        self.held["USBILL"] = [_flat(month, Decimal(5)) for month in months]

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol not in self.held:
            raise ValueError(f"never held daily bars for {line.symbol} on {line.venue}")
        return self.held[line.symbol]

    traded = __call__


@pytest.fixture
def rows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two made-up London rows, confirmed and frozen: gold, and the FTSE 100's fund."""
    folder, frozen = tmp_path / "rows", tmp_path / "frozen.toml"
    folder.mkdir()
    for module in (card_rows, card_freeze):
        monkeypatch.setattr(module, "CARDS", folder)
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", frozen)
    funds = {"gold": "SGLN", "shares": "ISF"}
    for name, fund in funds.items():
        (folder / f"{name}.toml").write_text(ROW.format(fund=fund), "utf-8")
    marks = "\n".join(f'{name} = "{card_freeze.mark(name)}"' for name in funds)
    known = "\n".join(f'{name} = "abc"' for name in funds)
    frozen.write_text(f"[rows]\n{marks}\n[confirmed]\n{known}\n", "utf-8")


def _asked(name: str, door: Door) -> tuple[str, list[int]]:
    """The judge's own command asked of one row: its words, and the fund's closes it would judge."""
    judged: list[int] = []

    def take(_: object, closes: Any, *__: object, **told: Any) -> tuple[str, ...]:
        judged.extend(closes[:, 1].tolist())
        return (str(told["said"]),)

    (said,) = judge_board.command(door, RAN, only=name, take=take)
    return said, judged


def _pence(bars: Sequence[Bar], days: int) -> list[int]:
    """The last closes of these bars, in pence."""
    return [round(bar.close * 100) for bar in bars[-days:]]


@pytest.mark.usefixtures("rows")
def test_the_judge_answers_a_london_row_by_its_funds_word_of_dividends() -> None:
    """A fund that pays nothing is judged on its traded prices, and said so; one with no word of
    its dividends waits for it; a paying one is judged on its kept copy, in step alone."""
    door = Door()
    said, judged = _asked("gold", door)
    assert len(judged) > 480 and judged == _pence(door.held["SGLN"], len(judged)), said
    assert "on SGLN from" in said and "SGLN pays nothing" in said
    said, judged = _asked("shares", door)
    assert said.startswith("shares: WAITS DATA, ISF") and not judged
    assert "no word of its dividends" in said
    door.held["ISF" + TAG] = _times(door.held["ISF"], "0.9")
    said, judged = _asked("shares", door)
    assert len(judged) > 480 and judged == _pence(door.held["ISF" + TAG], len(judged)), said
    assert "pays nothing" not in said
    door.held["ISF" + TAG] = [replace(b, volume=1) for b in _times(door.held["ISF"], "0.01")]
    said, judged = _asked("shares", door)
    assert said.startswith("shares: WAITS DATA, ISF") and "ten times" in said and not judged
