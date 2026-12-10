"""The building blocks, known answers on hand-made bars: each fires on exactly the bars its
definition fixes, and not before it has seen enough."""

from __future__ import annotations

import ast
import random
import sys
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal, localcontext
from functools import partial
from pathlib import Path
from types import FrameType
from typing import Any

import pytest

from desk.eponymous_clenow_momentum import score
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import fast
from lab.block_base import DAYS_RANGE, Block, Kind
from lab.block_oscillators import RsiReader, share_rsi
from lab.block_stops import WALKED_STOPS
from lab.blocks import BLOCKS, LogSlope
from lab.spec import Spec


def _fire(name: str, bars: list[tuple[int, int, int]], holding: bool = False, **params: int) -> str:
    block: Block = BLOCKS[name].make(
        **{k: Decimal(v) if name == "trailing_stop" else v for k, v in params.items()}
    )
    out = ""
    for n, (high, low, close) in enumerate(bars):
        c, h, lo = map(Decimal, (close, high, low))
        bar = Bar(date(2020, 1, 1) + timedelta(n), c, h, lo, c, 1000)
        out += "1" if block.see(bar, holding) else "0"
    return out


FLAT = [(11, 9, 10)] * 3
SQUEEZE, LOOK = [(10, 10, 10)] * 6 + [(11, 11, 11)], {"n": 5, "look": 2}


@pytest.mark.parametrize(
    ("name", "bars", "holding", "params", "answer"),
    [
        ("highest_high", [*FLAT, (12, 10, 12), (13, 11, 13)], False, {"n": 3}, "00011"),
        ("lowest_low", [*FLAT, (9, 7, 8), (8, 7, 8)], False, {"n": 3}, "00010"),
        (
            "close_below_average",
            [(1, 1, 3), (1, 1, 3), (1, 1, 3), (1, 1, 2)],
            False,
            {"n": 3},
            "0001",
        ),
        (
            "close_above_average",
            [(1, 1, 1), (1, 1, 1), (1, 1, 1), (1, 1, 5)],
            False,
            {"n": 3},
            "0001",
        ),
        (
            "trailing_stop",
            [(1, 1, 100), (1, 1, 110), (1, 1, 100), (1, 1, 99)],
            True,
            {"pct": 10},
            "0001",
        ),
        ("trailing_stop", [(1, 1, 1), (1, 1, 1)], False, {"pct": 10}, "00"),
        ("no_stop", FLAT, True, {}, "000"),
        ("lower_run", [(10, 8, 9), (9, 7, 8), (8, 6, 7), (9, 7, 8)], False, {"n": 2}, "0010"),
        (
            "close_near_range_low",
            [(10, 0, 5), (10, 0, 5), (10, 0, 1), (10, 0, 9)],
            False,
            {"n": 3, "pct": 20},
            "0010",
        ),
        (
            "close_near_range_high",
            [(10, 0, 5), (10, 0, 5), (10, 0, 9), (10, 0, 1)],
            False,
            {"n": 3, "pct": 20},
            "0010",
        ),
        (
            "close_at_range_low",
            [*[(101, 99, 100)] * 3, (100, 98, 99), (100, 98, 98)],
            False,
            {"n": 3},
            "00011",
        ),
        ("close_at_range_low", [*FLAT, (10, 8, 8)], False, {"n": 3}, "0000"),
        ("close_lowest_of", [(1, 1, c) for c in (5, 4, 4, 6, 3)], False, {"n": 3}, "00101"),
        ("close_highest_of", [(1, 1, c) for c in (5, 6, 6, 4, 7)], False, {"n": 3}, "00101"),
        ("close_at_midpoint", [*FLAT, (10, 10, 10), (9, 9, 9)], False, {"n": 3}, "00010"),
        (
            "close_under_close_ago",
            [(5, 5, 5), (6, 6, 6), (7, 7, 7), (4, 4, 4), (8, 8, 8)],
            False,
            {"n": 2},
            "00010",
        ),
        ("close_at_or_under_average", [(3, 3, 3)] * 4, False, {"n": 3}, "0011"),
        (
            "big_move",
            [(c, c, c) for c in (100, 100, 120, 120, 120)],
            False,
            {"n": 2, "pct": 10},
            "00110",
        ),
        ("time_stop", FLAT, True, {"n": 2}, "011"),
        ("time_stop", FLAT, False, {"n": 2}, "000"),
        (
            "rising_score",
            [(c, c, c) for c in (100, 101, 102, 120)],
            False,
            {"n": 3, "pct": 10},
            "0010",
        ),
        (
            "rsi_under",
            [(c, c, c) for c in (10, 11, 12, 9, 8, 5)],
            False,
            {"n": 2, "pct": 10},
            "000001",
        ),
        (
            "highest_high_on_volume",
            [(11, 9, 10)] * 3 + [(13, 11, 12)],
            False,
            {"n": 3, "pct": 101},
            "0000",
        ),
        #: flat, so squeezed; 11 is 2 deviations (0.4) over the 5 closes' 10.2: over 1.5, on 2
        ("close_over_band_after_squeeze", SQUEEZE, False, {**LOOK, "k": Decimal("1.5")}, "0000001"),
        ("close_over_band_after_squeeze", SQUEEZE, False, {**LOOK, "k": Decimal(2)}, "0000000"),
        ("no_exit", FLAT, True, {}, "000"),
        ("no_filter", FLAT, False, {}, "111"),
    ],
)
def test_block_fires_on_the_bars_its_definition_fixes(
    name: str, bars: list[tuple[int, int, int]], holding: bool, params: dict[str, int], answer: str
) -> None:
    assert _fire(name, bars, holding, **params) == answer


def test_every_block_has_its_kind_and_parameters_in_range() -> None:
    assert {s.kind for s in BLOCKS.values()} == set(Kind)
    assert all(p.low < p.high for s in BLOCKS.values() for p in s.params.values())


def test_every_blocks_days_are_the_one_days_range() -> None:
    days = [p for s in BLOCKS.values() for p in s.params.values() if p == DAYS_RANGE]
    assert days and all(p is DAYS_RANGE for p in days)


def _ran(*steps: Callable[[], object]) -> int:
    """How many lines of Python, in any module, ran while `steps` ran one after another."""
    ran, previous = [0], sys.gettrace()

    def trace(_frame: FrameType, event: str, _arg: Any) -> Any:  # noqa: ANN401 - the tracer's own shape
        ran[0] += event == "line"
        return trace

    sys.settrace(trace)
    try:
        for step in steps:
            step()
    finally:
        sys.settrace(previous)
    return ran[0]


def test_a_rising_score_bar_costs_the_same_whatever_its_window() -> None:
    rng, ticks, closes = random.Random(5), 1_000_000, []  # noqa: S311 - a test draw
    for _ in range(1000):
        ticks += ticks * rng.randint(-118, 126) // 10_000
        closes.append(Decimal(ticks) / 10_000)
    cost = {}
    with localcontext(ARITHMETIC):
        for n in (10, 90, 200):
            slope = LogSlope(n)
            for i, c in enumerate(closes):
                if i == n + 5:
                    cost[n] = _ran(partial(slope.add, c), slope.score)
                else:
                    slope.add(c)
                if i >= n - 1:  # Clenow's regression walked afresh over the window
                    got, walked = slope.score(), score(closes[i - n + 1 : i + 1])
                    assert abs(got - walked) <= Decimal("1E-25"), (n, i)
                    assert (got > 0) == (walked > 0), (n, i)  # the sign the rule fires on
    assert len(set(cost.values())) == 1, cost  # a bar's work does not grow with the window


def test_the_lab_takes_only_its_score_from_the_retiring_clenow_desk_module() -> None:
    """One door, so retiring the module (R-RUNNER-127) moves one class: the score's one home."""
    takes = {
        (str(path), line.strip())
        for path in Path("lab").glob("*.py")
        for line in path.read_text(encoding="utf-8").splitlines()
        if "eponymous_clenow" in line
    }
    assert takes == {
        (
            str(Path("lab/blocks_parts.py")),
            "from desk.eponymous_clenow_momentum import RollingScore",
        )
    }


def _no_shared_body(*paths: Path) -> None:
    """No two functions across `paths` share one body of ten syntax nodes or more."""
    seen: dict[str, str] = {}
    for p in paths:
        for fn in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if not isinstance(fn, ast.FunctionDef):
                continue
            body = fn.body[1:] if ast.get_docstring(fn) else fn.body
            if sum(1 for s in body for _ in ast.walk(s)) >= 10:
                key = "".join(ast.dump(s, annotate_fields=False) for s in body)
                at = f"{p}:{fn.lineno}:{fn.name}"
                assert seen.setdefault(key, at) == at, at


def test_no_two_rungs_functions_share_one_body() -> None:
    """The copies merged once: the box blocks, hand choice, intraday, scalping and promotion
    call or inherit the one body, the box's from the money lane's breakouts (ten syntax nodes
    or more, docstring aside)."""
    names = ("block_box", "hand_choice", "intraday", "scalping", "promotion")
    _no_shared_body(Path("desk/eponymous_breakouts.py"), *(Path(f"lab/{n}.py") for n in names))


def test_the_month_end_blocks_share_no_body() -> None:
    """The four month-end blocks fire through one `see` that reads their side, by the rule above."""
    _no_shared_body(Path("lab/block_months.py"))


def test_his_three_stops_are_blocks_a_catalogue_row_can_name() -> None:
    """A row names `highest_high` and `fixed_stop` (3 per cent): bought on the close of 12, its
    stop is 11.64; a close of 11.7 holds and a close of 11.64 sells, by the desk and the fast
    engine alike (rungs-stops-in-blocks)."""
    assert {name: BLOCKS[name] for name in WALKED_STOPS} == WALKED_STOPS
    bars = [[11, 9, 10]] * 3 + [[13, 11, 12], [12, 11, "11.7"], [12, 11, "11.64"]]
    spec = Spec.parse(
        {
            "name": "his fixed stop",
            **{"entry": "highest_high", "exit": "no_exit", "stop": "fixed_stop"},
            "filter": "no_filter",
            "params": {"entry": {"n": 3}, "exit": {}, "stop": {"pct": 3}, "filter": {}},
            "source": "his backtest spec, 29 Nov",
            "cases": [{"bars": bars, "wants": [0, 0, 0, 1, 1, 0]}],
        }
    )
    case = [
        Bar(date(2020, 1, 1) + timedelta(n), c, h, lo, c, 1000)
        for n, (h, lo, c) in enumerate(spec.cases[0].bars)
    ]
    assert fast.held(spec, fast.Shared(case)).tolist() == list(map(bool, spec.cases[0].wants))


def test_an_rsi_rows_entry_and_exit_read_one_rsi() -> None:
    """An RSI row's entry `rsi_under` and exit `rsi_over` of one `n` share one RSI, worked once a
    bar (rungs-rsi-under-one-rsi): closes 10, 11, 10 give exactly 50, neither under nor over it,
    and a 9 then Wilder's 25, under it."""
    entry, leave = BLOCKS["rsi_under"].make(n=2, pct=50), BLOCKS["rsi_over"].make(n=2, pct=50)
    share_rsi((entry, leave))
    assert isinstance(entry, RsiReader) and isinstance(leave, RsiReader)
    assert entry.rsi is leave.rsi
    fired = ""
    for n, c in enumerate(map(Decimal, (10, 11, 10, 9))):
        bar = Bar(date(2020, 1, 1) + timedelta(n), c, c, c, c, 1000)
        fired += f"{entry.see(bar, False):d}{leave.see(bar, True):d}"
    assert fired == "00000010"
