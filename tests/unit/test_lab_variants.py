"""Variants: a row's ranged settings make every combination, all counted, centre on a plateau."""

from __future__ import annotations

import ast
import gc
import tomllib
import tracemalloc
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any

import pytest
from test_lab_plateau import FAIL, PASS, PEAK, _AnyRule, _verdict
from test_strategy import _walk

from desk.lines import LINES
from desk.store import Bar
from desk.strategy import Rule
from lab import cell, plateau, rulebook, trials, variants
from lab.cell import Cell
from lab.spec import Spec, SpecRule

BOOK = tomllib.loads((Path(__file__).parents[2] / "lab" / "catalogue.toml").read_text("utf-8"))
ROW_RAW = {"name": "donchian_channel_breakout", **BOOK["donchian_channel_breakout"]}
ROW = Spec.parse(ROW_RAW)
#: What a variant's run of a 2,000-bar line may peak at, whatever the variant count (O360).
CEILING = 2**20


def test_twelve_variants_all_counted_and_the_pick_is_the_plateau_centre(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cell, "STRATEGIES", _AnyRule())
    assert ROW.ranges == {("entry", "n"): (10, 20, 40), ("exit", "n"): (10, 20, 40, 80)}
    made = variants.variants(ROW)
    assert len(made) == 12 and len({v.spec.name for v in made}) == 12
    assert made[0].spec.params["entry"] == {"n": 10} and made[0].spec.params["exit"] == {"n": 10}
    assert made[-1].setting == (40, 80) and ROW.params["entry"] == {"n": 20}
    assert not made[0].spec.ranges
    assert all(variants.find({ROW.name: ROW}, v.spec.name) == v.spec for v in made)
    made_rule = variants.rule({ROW.name: ROW}, made[0].spec.name)  #: a cell runs it bare
    assert made_rule.__module__ == "lab.spec" and made_rule.__name__ == "SpecRule"
    rising = [Bar(date(2026, 1, 1 + k), *(Decimal(k + 1),) * 4, 1) for k in range(15)]

    def said(rule: Rule) -> list[bool]:
        return [rule.step(bar, False) for bar in rising]

    assert said(made_rule()) == said(SpecRule(made[0].spec)) != said(SpecRule(ROW))
    shared = {**ROW_RAW, "ranges": {"entry+exit": {"n": [10, 20]}}}
    assert variants.variants(Spec.parse(shared))[0].spec.params["exit"] == {"n": 10}
    with pytest.raises(ValueError, match="one setting"):  # the places disagree: two settings
        Spec.parse({**shared, "params": {**ROW_RAW["params"], "exit": {"n": 40}}})
    four = {"entry": {"n": 4}, "stop": {"n": 4}}
    box = {"name": "darvas_box", **BOOK["darvas_box"], "params": four}
    seven = {"entry": {"n": 7}, "exit": {"n": 7}}
    demark = {"name": "demark_sequential", **BOOK["demark_sequential"], "params": seven}
    for row in (box, demark):  # each setting reaches its blocks: the case's answers move
        with pytest.raises(ValueError, match="case 0 gives"):
            Spec.parse(row)
    for stray in (ROW.name, f"{ROW.name}[entry.n=30,exit.n=10]", "nobody[entry.n=10]"):
        with pytest.raises(ValueError, match="no variant"):
            variants.find({ROW.name: ROW}, stray)

    register = tmp_path / "trials.jsonl"
    trials.start(register)
    trials.ask(register, "donchian")
    names = [v.spec.name for v in made]
    assert trials.enter(register, "donchian", names) == 12 == trials.count(register, "donchian")

    def edge(setting: plateau.Setting) -> str:
        return PEAK if setting == (40, 80) else PASS if setting[1] <= 40 else FAIL

    surface = {v.setting: _verdict(edge(v.setting), v.spec.name) for v in made}
    chosen = plateau.choose(list(ROW.ranges.values()), surface)
    assert chosen.setting == (20, 20) and chosen.passed
    assert max(surface, key=lambda s: surface[s].t or 0) == (40, 80), "the best is a lone peak"
    tree = ast.parse(Path(variants.__file__).read_text("utf-8"))  #: the rule book may import it
    read = {
        "." * n.level + (n.module or "") for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
    }
    read |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    lab = {module for module in read if module.startswith(("lab", "."))}
    assert lab == {"lab.spec"}, "variants reaches the rule book back through lab: a cycle (#1608)"


@pytest.mark.parametrize("name", [name for name, row in BOOK.items() if "ranges" in row])
def test_every_ranged_row_centres_on_a_plateau(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cell, "STRATEGIES", _AnyRule())
    row = Spec.parse({"name": name, **BOOK[name]})
    made = variants.variants(row)
    chosen = plateau.choose(
        list(row.ranges.values()), {v.setting: _verdict(PASS, v.spec.name) for v in made}
    )
    assert chosen.passed, f"{name}: an all-passing surface shows no plateau"
    own = tuple(row.params[place.split("+")[0]][param] for place, param in row.ranges)
    assert chosen.setting == own, f"{name}: its published setting is not its ranges' centre"


@pytest.mark.parametrize(
    "ranges",
    [
        {"entry": {"x": [10, 20]}},
        {"stop": {"n": [10, 20]}},
        {"entry": {"n": [10, 5000]}},
        {"entry": {"n": [10, 20, 10]}},
        {"entry": {"n": []}},
        {"entry": {"n": 10}},
        {"entry": {"n": [40, 10, 20]}},
        {"bogus": {}},
        {"entry+entry": {"n": [10, 20]}},
        {"entry+stop": {"n": [10, 20]}},
        {"entry": {"n": [10, 20]}, "entry+exit": {"n": [10, 20]}},
        {"entry": {"n": {"from": 10, "to": 40, "step": 0}}},
        {"entry": {"n": {"from": 40, "to": 10, "step": 10}}},
        {"entry": {"n": {"from": 10, "to": 40}}},
        {"entry": {"n": {"from": 10, "to": 40, "step": "1.5"}}},
        5,
    ],
)
def test_a_range_off_the_row_or_outside_its_block_is_refused(ranges: object) -> None:
    with pytest.raises(ValueError, match="spec donchian"):
        Spec.parse({**ROW_RAW, "ranges": ranges})
    with pytest.raises(ValueError, match="no ranges"):
        variants.variants(Spec.parse({**ROW_RAW, "ranges": {}}))


def test_a_from_to_step_range_with_an_order_rule_expands_once() -> None:
    kell = {"name": "kell_breakout", **BOOK["kell_breakout"]}
    span = {"from": 5, "to": 201, "step": 1}
    ema = {
        **kell,
        "ranges": {"filter": {"n": span, "slow": span}},
        "order": ["filter.n < filter.slow"],
    }
    row = Spec.parse(ema)
    assert row.ranges[("filter", "n")] == tuple(range(5, 202)) and row.order
    made = variants.variants(row)
    assert len(made) == 19_306 and all(v.setting[0] < v.setting[1] for v in made)
    assert len(variants.variants(Spec.parse({**ema, "order": []}))) == 197 * 197
    stepped = {**kell, "ranges": {"entry": {"n": {"from": 10, "to": 41, "step": 10}}}}
    assert Spec.parse(stepped).ranges == {("entry", "n"): (10, 20, 30, 40)}
    for bad in (["filter.n < filter.n"], ["filter.n < exit.n"], ["filter.n > filter.slow"], [5], 5):
        with pytest.raises(ValueError, match="spec kell_breakout order"):
            Spec.parse({**ema, "order": bad})
    chain = replace(row, ranges=rulebook.ranges(row))  # the chain's ranges: the rule by its names
    n, slow = (list(chain.ranges).index(("filter", k)) for k in ("n", "slow"))
    assert all(v.setting[n] < v.setting[slow] for v in variants.variants(chain))
    with pytest.raises(ValueError, match="not among the ranges"):
        variants.variants(replace(row, ranges={("entry", "n"): (10, 20)}))
    with pytest.raises(ValueError, match="no variant"):  # every pair is out of order: empty
        Spec.parse({**ema, "order": ["filter.n < filter.slow", "filter.slow < filter.n"]})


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
