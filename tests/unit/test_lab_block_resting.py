"""The resting stop by hand: a stop at the broker sells inside the day at the worse of its level
and the open, where a stop read at the close would have waited."""

from __future__ import annotations

import tomllib
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest

from desk.lines import LINES
from desk.orders import Settings
from desk.store import Bar
from lab import card_rows, cell, rulebook, rung
from lab.block_resting import RESTING_STOPS
from lab.blocks import BLOCKS
from lab.cell import Cell
from lab.spec import Spec, made

VUSA = next(line for line in LINES if line.symbol == "VUSA")
FLAT = [(90, 90, 90, 90)] * 3
SIGNAL = (90, 100, 90, 100)  #: a close of 100 over the highs before it: bought at the next open


def _bars(days: Sequence[tuple[float, float, float, float]]) -> tuple[Bar, ...]:
    """Bars of (open, high, low, close), a day each."""
    bars = []
    for n, day in enumerate(days):
        opened, high, low, close = (Decimal(str(price)) for price in day)
        bars.append(Bar(date(2020, 1, 1) + timedelta(n), opened, high, low, close, 1000))
    return tuple(bars)


def _priced(
    monkeypatch: pytest.MonkeyPatch,
    days: Sequence[tuple[float, float, float, float]],
    stop: str = "resting_fixed",
    leave: str = "no_exit",
    **params: Any,
) -> list[tuple[int, int, Decimal, bool]]:
    """A planted row's trades on the first rung: the day bought, the day sold, the price a share
    was sold at and whether it was still held at the end."""
    row = {
        "name": "planted",
        "source": "by hand",
        "entry": "highest_high",
        "exit": leave,
        "stop": stop,
        "filter": "no_filter",
        "params": {
            "entry": {"n": 3},
            "exit": {"n": 2} if leave != "no_exit" else {},
            "stop": params or {"pct": 5},
        },
        "cases": [{"bars": [[1, 1, 1]], "wants": [False]}],
    }
    spec, bars = Spec.parse(row), _bars(days)
    rule = made(spec)
    monkeypatch.setattr(rulebook, "specs", lambda *_: {"planted": spec})
    monkeypatch.setattr(rulebook, "rule", lambda *_: rule)
    record = cell.run(Cell("planted", VUSA, bars[0].day, bars[-1].day), bars)
    at = {bar.day: n for n, bar in enumerate(bars)}
    done = rung.priced(record, bars, Settings(Decimal(10_000)), {})
    return [(at[p.held[0]], at[p.held[1]], p.received / p.shares, p.marked) for p in done]


HELD = [*FLAT, SIGNAL, (101, 102, 96, 101)]  #: bought on day 4 at 101, its stop resting at 95


@pytest.mark.parametrize(
    ("after", "sold"),
    [
        #: touched inside the day and closed back over it: sold at the level, that day
        ([(99, 100, 94, 98), (98, 99, 97, 98)], [(4, 5, Decimal(95), False)]),
        #: a low exactly on the level reaches it
        ([(99, 100, 95, 98), (98, 99, 97, 98)], [(4, 5, Decimal(95), False)]),
        #: opened through it: sold at that open, the worse of the two
        ([(93, 96, 92, 95), (95, 96, 95, 96)], [(4, 5, Decimal(93), False)]),
        #: never reached: still held, marked at the last close
        ([(99, 100, 95.01, 98)], [(4, 5, Decimal(98), True)]),
    ],
)
def test_a_resting_stop_sells_inside_the_day_at_the_worse_of_its_level_and_the_open(
    monkeypatch: pytest.MonkeyPatch, after: Any, sold: Any
) -> None:
    assert _priced(monkeypatch, [*HELD, *after]) == sold


def test_the_rules_own_exit_sells_at_the_next_open_while_the_stop_is_never_reached(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Day 5's close of 97 is under its two-day average of 99: sold at day 6's open of 98; an open
    of 94, under the resting 95, is the stop's sale at that same open."""
    down = [*HELD, (100, 101, 96, 97)]
    for opened in (98, 94):
        days = [*down, (opened, 99, 94, 98)]
        want = [(4, 6, Decimal(opened), False)]
        assert _priced(monkeypatch, days, leave="close_below_average") == want


def test_the_day_of_the_buy_can_stop_it_and_an_open_through_the_stop_buys_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    later = (97, 98, 97, 98)
    bought = [*FLAT, SIGNAL, (101, 102, 94, 97), later]
    assert _priced(monkeypatch, bought) == [(4, 4, Decimal(95), False)]
    for opened in (95, 94):  #: at the stop and under it
        assert _priced(monkeypatch, [*FLAT, SIGNAL, (opened, 98, 94, 97), later]) == []


def test_the_desks_own_floor_sells_first_when_it_is_the_tighter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A row's stop 20 per cent down rests under the desk's own ten: the desk's sells, at 90."""
    days = [*HELD, (99, 100, 89, 98), (98, 99, 97, 98)]
    assert _priced(monkeypatch, days, pct=20) == [(4, 5, Decimal(90), False)]


def test_a_trailing_level_raised_at_a_close_rests_from_the_next_day(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The lowest low of two days: 90 at the signal, 90 after day 4 (low 96), 96 after day 5
    (low 98). Day 5's own low is not tested against the 96 it makes; day 6's is."""
    days = [*HELD, (101, 104, 98, 103), (103, 104, 95, 102), (102, 103, 101, 102)]
    want = [(4, 6, Decimal(96), False)]
    assert _priced(monkeypatch, days, "resting_support", n=2, pct=0) == want


def test_an_atr_stop_rests_only_once_its_range_is_known_and_guards_no_buy_before() -> None:
    """Two ranges of 2 make an ATR of 2: under a close of 100 at twice it, the stop rests at 96."""
    block = BLOCKS["resting_atr"].make(n=2, k=Decimal(2), step=Decimal(0))
    said = []
    for bar in _bars([(100, 101, 99, 100)] * 3):
        block.see(bar, False)
        said.append(block.ready)
    assert said == [False, False, True]
    held = _bars([(100, 101, 96.01, 97), (97, 98, 96, 97)])
    assert [block.see(bar, True) for bar in held] == [False, True]


def test_a_stop_not_under_the_signals_close_guards_no_buy() -> None:
    """A close on the lowest low of its days leaves no room for a stop under it."""
    block = BLOCKS["resting_support"].make(n=2, pct=Decimal(0))
    for bar in _bars([(100, 101, 99, 100), (100, 101, 99, 99)]):
        block.see(bar, False)
    assert not block.ready


def test_no_row_the_board_judges_names_a_stop_the_board_cannot_fill() -> None:
    """The judge's one account book trades once a day, at an open or a close (RB-658): it would
    sell a resting stop at the next open, a false price. Until it can fill one, no row the board
    reads names one."""
    rows = {name: spec.stop for name, spec in rulebook.specs().items()}
    for path in card_rows.CARDS.glob("*.toml"):
        rows[path.stem] = tomllib.loads(path.read_text(encoding="utf-8")).get("stop", "")
    assert [name for name, stop in rows.items() if stop in RESTING_STOPS] == []
