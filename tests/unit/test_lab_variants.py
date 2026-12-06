"""Variants: a row's ranged settings make every combination, all counted, centre on a plateau."""

from __future__ import annotations

import ast
import re
import time
import tomllib
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_fast import _desk, _series
from test_lab_plateau import FAIL, PASS, PEAK, _AnyRule, _verdict

from desk.store import Bar
from desk.strategy import Rule
from lab import cell, fast, plateau, rulebook, trials, variants
from lab.grid import Bools
from lab.spec import Spec, SpecRule

BOOK = tomllib.loads((Path(__file__).parents[2] / "lab" / "catalogue.toml").read_text("utf-8"))
ROW_RAW = {"name": "donchian_channel_breakout", **BOOK["donchian_channel_breakout"]}
ROW = Spec.parse(ROW_RAW)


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
    with pytest.raises(ValueError, match="case 0 gives"):  # the box's sessions reach its blocks
        Spec.parse(box)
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


QUICK = 6  #: the quick preset's values a dimension, both ends in (grid-trawl-presets)


def _held(row: Spec) -> tuple[variants.Variant, ...]:
    """The variants a row is held to the desk on: every one up to 1,000, past that its ranges'
    corners, its published setting and the quick preset's even spread (B2)."""
    made = variants.variants(row)
    if len(made) <= 1000:
        return made
    spread = [
        {r[round(k * (len(r) - 1) / (QUICK - 1))] for k in range(QUICK)}
        for r in row.ranges.values()
    ]
    own = tuple(row.params[place.split("+")[0]][param] for place, param in row.ranges)
    sampled = (all(x in s for x, s in zip(v.setting, spread, strict=True)) for v in made)
    return tuple(v for v, quick in zip(made, sampled, strict=True) if quick or v.setting == own)


def _hold(made: tuple[variants.Variant, ...]) -> None:
    """Each variant held as the desk's engine holds it on every golden series, bar by bar."""
    for label, raw in _series().items():  # the swinging volume of test_lab_fast, so volume trades
        bars = tuple(
            replace(b, volume=1000 + 900 * (k * 7 % 5 - 2) // 2) for k, b in enumerate(raw)
        )
        shared = fast.Shared(bars)
        for each in made:
            found, desk = fast.held(each.spec, shared).tolist(), _desk(each.spec, bars)
            apart = {k for k, (a, b) in enumerate(zip(found, desk, strict=True)) if a != b}
            assert not apart, f"{each.spec.name} on {label}: the engines part at {apart}"


def test_every_variant_matches_the_desk_engine_before_it_is_judged() -> None:
    begun = time.monotonic()
    book = {name: Spec.parse({"name": name, **row}) for name, row in BOOK.items()}
    del book["zweig_breadth_thrust"]  # judged on ratio bars by the desk alone, never the fast grid
    made = tuple(each for row in book.values() if row.ranges for each in _held(row))
    _hold(made)
    assert len(made) > 150 and time.monotonic() - begun < 80, "every variant, quicker than 80 s"


def test_a_big_row_is_held_on_its_corners_and_quick_sample(monkeypatch: pytest.MonkeyPatch) -> None:
    begun = time.monotonic()
    wide = {"n": {"from": 5, "to": 104, "step": 1}, "slow": {"from": 5, "to": 204, "step": 1}}
    big = Spec.parse({"name": "kell_breakout", **BOOK["kell_breakout"], "ranges": {"filter": wide}})
    held = _held(big)
    assert len(variants.variants(big)) == 20_000 and len(held) == 37
    corners = {(5, 5), (5, 204), (104, 5), (104, 204)}
    assert corners | {(10, 20)} <= {v.setting for v in held}, "corners and its published setting"
    _hold(held)
    corner, real = held[0], fast.held
    assert corner.setting == (5, 5)

    def parted(spec: Spec, shared: fast.Shared) -> Bools:
        out = real(spec, shared).copy()
        out[-1] ^= spec.name == corner.spec.name  # the fast engine wrong on the corner's last bar
        return out

    monkeypatch.setattr(fast, "held", parted)
    with pytest.raises(AssertionError, match=re.escape(corner.spec.name)):
        _hold(held)
    assert time.monotonic() - begun < 20, "a big row held in the 20 s the test has"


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
