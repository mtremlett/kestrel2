"""The fast engine for spec rows against the desk's own: the same position after every bar of
the golden series, cut short and whole, for each row, or a refusal, never a guess."""

from __future__ import annotations

import ast
import gc
import tomllib
import tracemalloc
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any

import pytest
from test_strategy import GOLDEN, START, _bars, _jumpy, _walk

from desk.lines import LINES
from desk.store import Bar
from lab import blocks, cell, fast, grid, rulebook, variants
from lab.cell import Cell
from lab.spec import Spec, SpecRule

#: Either side of the warm-ups, and the middle of a walk.
CUTS = (0, 1, 2, 9, 10, 11, 19, 20, 21, 99, 100, 101, 199, 200, 201, 777)
#: What a variant's run of a 2,000-bar line may peak at, whatever the variant count (O360).
CEILING = 2**20
#: What the fast engine refuses on the golden series: nothing.
REFUSED = 0


def _row(name: str, n: int, blocks_: tuple[str, str, str], **given: dict[str, Any]) -> Spec:
    """A row of entry `n` days, with the exit, stop and filter blocks named; its one known
    answer is a flat run of `n` bars, a breakout, then a collapse."""
    flat = [[11, 9, 10]] * n
    case = {"bars": [*flat, [13, 11, 12], [10, 7, 8]], "wants": [0] * n + [1, 0]}
    return Spec.parse(
        {
            "name": name,
            "entry": "highest_high",
            "exit": blocks_[0],
            "stop": blocks_[1],
            "filter": blocks_[2],
            "params": {"entry": {"n": n}, "exit": {"n": 10}, "stop": {}, "filter": {}} | given,
            "source": "a test row",
            "cases": [case],
        }
    )


LOW, AVG, TRAIL, NONE, ABOVE, ALL = (
    "lowest_low",
    "close_below_average",
    "trailing_stop",
    "no_stop",
    "close_above_average",
    "no_filter",
)
ROWS = (
    _row("donchian 20/10", 20, (LOW, NONE, ALL)),
    _row("donchian 5/5", 5, (LOW, NONE, ALL), exit={"n": 5}),
    _row("sma exit", 60, (AVG, NONE, ALL), exit={"n": 50}),
    _row("stopped", 55, (LOW, TRAIL, ALL), stop={"pct": 10}),
    _row("tight", 10, (AVG, TRAIL, ABOVE), stop={"pct": "2.5"}, filter={"n": 10}),
    _row("filtered", 100, (LOW, TRAIL, ABOVE), stop={"pct": 1}, filter={"n": 50}),
    _row("his fixed", 20, (LOW, "fixed_stop", ALL), stop={"pct": 3}),
    _row("his trail", 20, (LOW, "support_trail", ALL), stop={"n": 5, "pct": "0.5"}),
    _row("his ratchet", 20, (LOW, "atr_ratchet", ALL), stop={"n": 14, "k": 2, "step": 1}),
)


def _desk(spec: Spec, bars: Sequence[Bar]) -> list[bool]:
    """The row in the market or out of it after each bar, by the desk's own engine."""
    rule, holding, out = SpecRule(spec), False, []
    for bar in bars:
        holding = rule.step(bar, holding)
        out.append(holding)
    return out


def _series() -> dict[str, tuple[Bar, ...]]:
    out = {}
    for label in GOLDEN:
        kind, seed = label.split()
        out[label] = _walk(int(seed), 1200) if kind == "walk" else _jumpy(int(seed))
    return out


def test_every_row_trades_on_the_golden_series_as_the_desk_trades() -> None:
    refused, trades = 0, 0
    for label, bars in _series().items():
        for spec in ROWS:
            desk = _desk(spec, bars)
            trades += sum(a and not b for a, b in zip(desk, [False, *desk], strict=False))
            for cut in (*CUTS, len(bars)):
                try:
                    found = fast.held(spec, fast.Shared(bars[:cut])).tolist()
                except grid.TooClose:
                    refused += 1
                    continue
                assert found == desk[:cut], f"{spec.name} on {label}, its first {cut} bars"
    assert trades > 100  # the rows trade, so the match means something
    assert refused == REFUSED


def test_a_row_with_two_filters_holds_as_the_desk_holds_it() -> None:
    case = {"bars": [[11, 9, 10]] * 9 + [[13, 11, 12], [10, 7, 8]], "wants": [0] * 9 + [1, 0]}
    stack = {"a": 2, "b": 3, "c": 5}  # the second filter, often false on a new 3-day high
    params = {"entry": {"n": 3}, "exit": {"n": 3}, "stop": {}, "filters": [{}, stack]}
    places = {"entry": "highest_high", "exit": LOW, "stop": NONE, "filters": [ALL, "ema_stack"]}
    row = {"name": "two", "params": params, "source": "a test", "cases": [case]} | places
    spec = Spec.parse(row)
    bitten = 0  # series on which the second filter forbids a day the entry and first allow
    for bars in _series().values():
        desk = _desk(spec, bars)
        bitten += desk != _desk(replace(spec, filters=()), bars)
        assert fast.held(spec, fast.Shared(bars)).tolist() == desk
    assert bitten


def test_the_fast_engine_has_a_firing_for_every_block_that_needs_no_position() -> None:
    assert {*fast.FIRES, *fast.DATED, *fast.VOLUMED} == set(blocks.BLOCKS) - {
        "trailing_stop",
        "time_stop",
        "under_entry_low",
        "darvas_box",
        "darvas_stop",
        "fixed_stop",
        "support_trail",
        "atr_ratchet",
        "breadth_thrust",  # on ratio bars, not price bars: the fast engine serves none
    }
    assert fast.Shared(_walk(1, 30)).fires("every_close", {}).all()  #: row 101's every close


def test_a_fast_block_with_two_sides_is_written_once() -> None:
    tree = ast.parse(Path(fast.__file__).with_name("fast_parts.py").read_text(encoding="utf-8"))
    handed_on = [
        f.name
        for f in tree.body
        if isinstance(f, ast.FunctionDef)
        and len(f.body) == 1
        and isinstance(ret := f.body[0], ast.Return)
        and isinstance(ret.value, ast.Call)
        and any(isinstance(k.value, ast.Constant) for k in ret.value.keywords)
    ]
    assert not handed_on, f"wrappers naming only a side: {handed_on}"


def test_rows_on_one_line_share_one_working_of_a_block() -> None:
    shared = fast.Shared(_walk(1, 300))
    first = shared.fires("highest_high", {"n": 20})
    assert shared.fires("highest_high", {"n": 20}) is first
    assert shared.fires("highest_high", {"n": 21}) is not first


def test_a_close_exactly_on_the_stop_sells_and_a_penny_over_holds() -> None:
    spec = ROWS[3]  # donchian 55, trailing 10 per cent: from a held peak of 102, 91.8 is the stop
    for last, held in (("91.8", False), ("91.81", True)):
        closes = ["100"] * 55 + ["102", "102", last]
        bars = [
            Bar(START + timedelta(n), Decimal(c), Decimal(c) + 1, Decimal(79), Decimal(c), 1000)
            for n, c in enumerate(closes)
        ]
        assert _desk(spec, bars)[-1] is held
        assert fast.held(spec, fast.Shared(bars)).tolist()[-1] is held


def test_prices_too_close_for_floating_point_are_refused() -> None:
    bars = list(_bars([100] * 60 + [101, 100, 99]))
    last, price = bars[-1], Decimal("90.0000000000000000000000001")
    bars[-1] = Bar(last.day, price, last.high, last.low, price, 1000)
    with pytest.raises(grid.TooClose):
        fast.held(ROWS[3], fast.Shared(bars))


def test_the_fast_engine_matches_the_desk_on_the_golden_fixture() -> None:
    book = tomllib.loads((Path(__file__).parents[2] / "lab" / "catalogue.toml").read_text("utf-8"))
    for n, (label, raw) in enumerate(_series().items()):
        bars = tuple(  # a swinging volume, so the volume rows trade
            replace(b, volume=1000 + 900 * (k * 7 % 5 - 2) // 2) for k, b in enumerate(raw)
        )
        shared = fast.Shared(bars)  # one working of each block for every row on the line
        for name, row in book.items():
            spec = Spec.parse({"name": name, **row})
            if name == "zweig_breadth_thrust":  # judged on ratio bars, not this price series
                continue
            made = variants.variants(spec) if spec.ranges and not n else ()  # the grid's too
            for each in (spec, *(variant.spec for variant in made)):
                found, desk = fast.held(each, shared).tolist(), _desk(each, bars)
                apart = [k for k, (a, b) in enumerate(zip(found, desk, strict=True)) if a != b]
                assert apart == [], f"{each.name} on {label}"
    demark = {"name": "demark_sequential", **book["demark_sequential"]}
    with pytest.raises(ValueError, match="case 0 gives"):  # a setting, not the book's constant
        Spec.parse({**demark, "params": {"entry": {"n": 7}, "exit": {"n": 7}}})


def test_a_close_exactly_on_a_keltner_band_is_not_beyond_it() -> None:
    over, under = "close_over_keltner_band", "close_under_keltner_band"
    # each last close is the band to the penny (exact margin 0): neither engine fires on it
    ties = ((9, 375, over, 10), (5, 86, over, 10), (36, 861, under, 5), (36, 1095, under, 5))
    for seed, cut, block, n in ties:
        bars = _walk(seed, 1200)[:cut]
        assert not fast.Shared(bars).fires(block, {"n": n})[-1], (seed, cut)
        desk = blocks.BLOCKS[block].make(n)
        assert not [desk.see(bar, False) for bar in bars][-1], (seed, cut)


def test_the_closing_low_and_high_of_n_closes_fire_as_the_desks_blocks() -> None:
    bars = _walk(3, 1200)  # Double 7's two blocks, before their row stands (rungs-double-7)
    for block in ("close_lowest_of", "close_highest_of"):
        desk, found = blocks.BLOCKS[block].make(7), fast.Shared(bars).fires(block, {"n": 7})
        assert found.tolist() == [desk.see(bar, False) for bar in bars] and found.sum() > 50


def _peak(work: Callable[[], object]) -> int:
    """The most memory `work` holds at once: the lower of two goes. Python rebuilds its table of
    SpecRule's subclasses once in so many classes made (37 KB at 637 of them, measured 12 Dec), so
    a rebuild inside one go read as a leak and turned main red; a leak is in both goes."""
    peaks = []
    for _ in range(2):
        gc.collect()  # the collector's count where each go leaves it
        tracemalloc.start()
        work()
        peaks.append(tracemalloc.get_traced_memory()[1])
        tracemalloc.stop()
    return min(peaks)


def test_a_peak_leaves_out_what_is_built_once_and_keeps_what_every_go_leaks() -> None:
    once, kept = [40_000], [bytearray(1)]
    assert _peak(lambda: bytearray(once.pop()) if once else None) < 4_000
    assert _peak(lambda: kept.append(bytearray(40_000))) > 40_000


def test_a_cell_of_a_long_line_peaks_the_same_whatever_its_variant_count() -> None:
    """O360: the plateau runs each variant of a cell's row on the cell's line (`verdict.ready`,
    `cell.run`): what one builds is let go before the next, so nine peak as one does."""
    bars, line = _walk(1, 2000), LINES[0]
    made = variants.variants(rulebook.specs()["connors_rsi2"])
    cell.run(Cell(made[0].spec.name, line, bars[0].day, bars[-1].day), bars)  # caches filled
    peaks = []
    for count in (1, len(made)):

        def runs(some: int = count) -> None:
            for each in made[:some]:
                cell.run(Cell(each.spec.name, line, bars[0].day, bars[-1].day), bars)
                gc.collect()  # rulebook.rule's classes are cycles, the collector's to free

        peaks.append(_peak(runs))
    assert len(made) == 9 and peaks[1] < CEILING and peaks[1] < peaks[0] * 1.1, peaks


def test_a_cells_peak_at_a_thousand_variants_is_within_a_tenth_of_its_peak_at_ten(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """rungs-fast-peak-bounded: a variant is made from its name (`variants.find`), never by
    building every variant of its row, so a cell of a row of 1,000 peaks as one of 10 does."""
    raw = tomllib.loads(rulebook.CATALOGUE.read_text(encoding="utf-8"))["connors_rsi2"]
    wide = {"entry": {"pct": list(range(5, 15))}, "exit": {"n": list(range(3, 13))}}
    bars, peaks = _walk(1, 2000), []
    for ranges in ({"entry": wide["entry"]}, {**wide, "filter": {"n": list(range(195, 205))}}):
        spec = Spec.parse({"name": "connors_rsi2", **raw, "ranges": ranges})
        book: tuple[Any, ...] = ({spec.name: raw}, {spec.name: spec}, {})  # one row, unread
        monkeypatch.setattr(rulebook, "_read", lambda _, kept=book: kept)
        made = variants.variants(spec)
        at = {(10,), (10, 5, 200)}  # the row's published settings
        one = next(v.spec.name for v in made if v.setting in at)
        held = Cell(one, LINES[0], bars[0].day, bars[-1].day)
        cell.run(held, bars)  # caches filled
        peaks.append((len(made), _peak(partial(cell.run, held, bars))))
    assert peaks[0][0] == 10 and peaks[1][0] == 1000 and peaks[1][1] < peaks[0][1] * 1.1, peaks
