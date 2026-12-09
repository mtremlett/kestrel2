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


def _hold(made: tuple[variants.Variant, ...]) -> int:
    """Each variant held as the desk's engine holds it on every golden series, bar by bar; the
    desk engine's steps it took, counted."""
    steps = 0
    for label, raw in _series().items():  # the swinging volume of test_lab_fast, so volume trades
        bars = tuple(
            replace(b, volume=1000 + 900 * (k * 7 % 5 - 2) // 2) for k, b in enumerate(raw)
        )
        shared = fast.Shared(bars)
        for each in made:
            found, desk = fast.held(each.spec, shared).tolist(), _desk(each.spec, bars)
            apart = {k for k, (a, b) in enumerate(zip(found, desk, strict=True)) if a != b}
            assert not apart, f"{each.spec.name} on {label}: the engines part at {apart}"
            steps += len(desk)
    return steps


#: Each ranged row's bound in variants held, each on every golden series (6,160 bars): the desk
#: steps it may take, counted, never a clock (rungs-variants-per-row, coordinator 743). A row not
#: named holds at most EACH, a row of three its three; all at most BOOK_HELD (744 on 6 Dec, 57 s
#: on the PC, 87 s GitHub; 762 on 8 Dec with KELTNER_BREAKOUT; 816 with CCI_TREND and
#: EMA_DISTANCE_REVERT, their 18 variants 3 s of the book's 110 s on the busy PC; 837 with his
#: three AVWAP_MEAN_REVERT rows, their 21 variants 1.6 s on the PC).
HELD = {"donchian_channel_breakout": 12, "connors_percent_b": 27, "ema_cross": 55}
HELD |= {"triple_ema_stack": 165, "price_vs_ema_vs_time": 11, "ema_pullback_reclaim": 135}
HELD |= {"rsi_trend_50": 33, "rsi_momentum_ema": 135, "donchian_breakout": 27}
HELD |= dict.fromkeys(("weinstein_stage", "faber_tactical", "dual_momentum"), 3)
HELD |= dict.fromkeys(("demark_sequential", "darvas_box", "mansfield_rs_momentum"), 3)
HELD |= {"avwap_mean_revert_week": 3}
EACH, BOOK_HELD, BARS = 9, 837, sum(len(bars) for bars in _series().values())


def _ranged(book: dict[str, dict[str, object]]) -> list[str]:
    """The rows held to the desk: every one with ranges but Zweig's, judged on ratio bars by the
    desk alone, never the fast grid."""
    return [n for n, row in book.items() if "ranges" in row and n != "zweig_breadth_thrust"]


@pytest.mark.parametrize("name", _ranged(BOOK))
def test_every_variant_matches_the_desk_engine_before_it_is_judged(name: str) -> None:
    made = _held(Spec.parse({"name": name, **BOOK[name]}))
    steps, bound = _hold(made), HELD.get(name, EACH) * BARS
    assert steps <= bound, f"{name}: {len(made)} variants took {steps} desk steps, its {bound}"


def test_every_catalogue_row_with_ranges_is_held_by_its_own_case() -> None:
    (mark,) = vars(test_every_variant_matches_the_desk_engine_before_it_is_judged)["pytestmark"]
    held, book = list(mark.args[1]), {**BOOK, "planted": BOOK["ema_cross"]}
    assert held == _ranged(BOOK) and set(_ranged(book)) - set(held) == {"planted"}
    assert sum(len(_held(Spec.parse({"name": n, **BOOK[n]}))) for n in held) > 150
    assert sum(HELD.get(n, EACH) for n in _ranged(book)) <= BOOK_HELD and set(HELD) <= set(held)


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
