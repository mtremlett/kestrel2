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


#: Each ranged row's share of the 80 s its variants are held in (rungs-variants-per-row): its worst
#: of three runs on 6 Dec, 61-67 s in all (68 s on GitHub), the sum under 80 s (A3). A row not named
#: shares what the named leave.
SHARES = {
    "donchian_channel_breakout": 0.6,
    "connors_three_day_high_low": 0.6,
    "connors_double_7": 0.6,
    "williams_r": 0.6,
    "donchian_fade_chop": 0.6,
    "weekly_reversal_jegadeesh": 0.6,
    "clenow_momentum": 11.8,
    "weinstein_stage": 0.6,
    "keltner_channel_trend": 1.0,
    "connors_rsi2": 0.6,
    "connors_percent_b": 6.3,
    "faber_tactical": 0.5,
    "kell_breakout": 0.6,
    "bollinger_squeeze": 3.2,
    "dual_momentum": 0.5,
    "dan_zanger_breakout": 0.6,
    "minervini_breakout": 0.8,
    "raschke_swing": 0.5,
    "demark_sequential": 0.5,
    "darvas_box": 0.5,
    "mansfield_rs_momentum": 0.5,
    "ema_cross": 2.0,
    "triple_ema_stack": 8.0,
    "price_vs_ema_vs_time": 0.5,
    "ema_pullback_reclaim": 12.3,
    "rsi_trend_50": 3.2,
    "rsi_momentum_ema": 15.0,
    "donchian_breakout": 2.5,
    "bb_squeeze_breakout": 3.5,
}


def _ranged(book: dict[str, dict[str, object]]) -> list[str]:
    """The rows held to the desk: every one with ranges but Zweig's, judged on ratio bars by the
    desk alone, never the fast grid."""
    return [
        name for name, row in book.items() if "ranges" in row and name != "zweig_breadth_thrust"
    ]


def _shares(names: list[str]) -> dict[str, float]:
    """Each row's seconds: its own in SHARES, or an even part of what the named leave of 80 s."""
    new = [name for name in names if name not in SHARES]
    spare = (80 - sum(SHARES[name] for name in names if name in SHARES)) / max(len(new), 1)
    return {name: SHARES.get(name, spare) for name in names}


@pytest.mark.parametrize("name", _ranged(BOOK))
def test_every_variant_matches_the_desk_engine_before_it_is_judged(name: str) -> None:
    begun = (
        time.process_time()
    )  # its own work: the cases run side by side, each worker's time apart
    made = _held(Spec.parse({"name": name, **BOOK[name]}))
    _hold(made)
    took, share = time.process_time() - begun, _shares(_ranged(BOOK))[name]
    assert took < share, f"{name}: {len(made)} variants took {took:.1f} s, its share {share} s"


def test_every_catalogue_row_with_ranges_is_held_by_its_own_case() -> None:
    (mark,) = vars(test_every_variant_matches_the_desk_engine_before_it_is_judged)["pytestmark"]
    held, book = list(mark.args[1]), {**BOOK, "planted": BOOK["ema_cross"]}
    assert held == _ranged(BOOK) and set(_ranged(book)) - set(held) == {"planted"}
    assert sum(len(_held(Spec.parse({"name": n, **BOOK[n]}))) for n in held) > 150
    assert sum(_shares(held).values()) <= 80 and sum(_shares(_ranged(book)).values()) <= 80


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
