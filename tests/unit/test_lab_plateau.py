"""Plateaus over peaks: the centre of a plateau promoted, never a lone peak."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from itertools import product
from typing import Any

import pytest
from test_lab_luck import DAY
from test_lab_rung import FREE, _walk, line_of

from desk import strategy
from desk.lines import LINES
from lab import cell, ladder, plateau, rulebook, rung, trials, variants, verdict
from lab.cell import Cell, Key, Trade
from lab.plateau import Grid, Setting
from lab.rung import Answer, Priced, Verdict

PASS, FAIL, PEAK = "0.010", "0.005", "0.030"  #: mean gains: 2.7, 1.3 and 8 standard errors
FIVE = (10, 20, 30, 40, 50)
SEVEN = (*FIVE, 60, 70)
Days = tuple[int, int]
Edge = Callable[[Setting], str]


class _AnyRule:
    """The desk's five rules have no settings yet: here every setting is a rule by name. A rule
    is still made as the desk makes it: one of the five from its class, any other from the rule
    book (`cell._held` where the grid refuses, S9)."""

    def __contains__(self, name: str) -> bool:
        return True

    def get(self, name: str) -> type[strategy.Rule] | None:
        return strategy.STRATEGIES.get(name)


@pytest.fixture(autouse=True)
def _a_rule_at_every_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cell, "STRATEGIES", _AnyRule())


def _verdict(edge: str, rule: str = "r", symbol: str = "VUSA", days: Days = (0, 9)) -> Verdict:
    """Thirty trades around this mean gain, judged by the first rung's own rule."""
    gains = [Decimal(edge) + Decimal("0.02") * (-1) ** n for n in range(30)]
    priced = tuple(
        Priced(Trade(DAY, DAY), 1, Decimal(1), 1 + g, FREE, (DAY, DAY), None) for g in gains
    )
    start, end = (DAY + timedelta(days=n) for n in days)
    cell_of = Cell("planted", line_of(symbol), start, end)  #: no author's figure waits on it
    made = rung.verdict(Key(cell_of, "code", "data"), priced)
    return replace(made, key=replace(made.key, cell=replace(cell_of, strategy=rule)))


def _surface(edge: Edge | str, *axes: tuple[int, ...]) -> dict[Setting, Verdict]:
    """A verdict at every setting of the grid: of one mean gain, or of each setting's own."""
    return {s: _verdict(edge if isinstance(edge, str) else edge(s), str(s)) for s in product(*axes)}


def _none(rule: str) -> Verdict:
    """One trade: no standard errors at all, so it fails and stands lowest."""
    whole = _verdict(PASS, rule)
    return rung.verdict(Key(whole.key.cell, "code", "data"), whole.trades[:1])


def _square(setting: Setting) -> str:
    """A plateau three settings square at 20 to 40, a rise at its corner (20, 20), and a
    lone peak at (60, 60), the best score on the grid."""
    if setting == (60, 60):
        return PEAK
    inside = all(20 <= value <= 40 for value in setting)
    return ("0.015" if setting == (20, 20) else PASS) if inside else FAIL


def test_the_centre_of_a_plateau_is_promoted_and_the_lone_peak_is_not() -> None:
    grid, surface = (SEVEN, SEVEN), _surface(_square, SEVEN, SEVEN)
    assert plateau.DEPTH == 2 and Decimal("0.1") == plateau.STEP
    assert _verdict(PEAK).passed and _verdict(PASS).passed and not _verdict(FAIL).passed
    depths = plateau.depths(grid, surface)
    assert depths[60, 60] == 1, "a peak alone: every setting beside it failed"
    assert depths[30, 30] == 2 and depths[20, 20] == depths[40, 30] == 1 and depths[50, 50] == 0
    chosen = plateau.choose(grid, surface)
    assert chosen.setting == (30, 30) and chosen.passed and chosen.depth == 2
    assert chosen.verdict is surface[30, 30] and chosen.floor == surface[30, 30].t
    best = max(surface, key=lambda s: surface[s].t or 0)
    assert best == (60, 60) != chosen.setting, "the best score on the grid is not the choice"
    #: the peak alone on the grid: the deepest there is, shown, and not promoted
    flat = {s: _verdict(FAIL, str(s)) for s in product((20, 30, 40), repeat=2)}
    alone = plateau.choose(grid, surface | flat)
    assert (alone.setting, alone.depth, alone.passed) == ((60, 60), 1, False)
    assert alone.floor == _verdict(FAIL).t
    #: nothing passed anywhere: shown at depth nothing, on the best of the worst ground,
    #: where a score below nothing still stands above no score at all
    low = {(10,): _verdict("-0.010", "a"), (20,): _verdict("-0.010", "b"), (40,): _none("c")}
    none = plateau.choose((FIVE,), _surface(FAIL, FIVE) | low)
    assert (none.setting, none.depth, none.passed) == ((10,), 0, False)
    assert none.floor == low[10,].t and (none.floor or 0) < 0
    beside = plateau.choose((FIVE[:3],), _surface(FAIL, FIVE[:3]) | {(20,): _none("c")})
    assert beside.floor is None, "a neighbour with one trade has no score to stand on"


def test_the_centre_is_the_setting_deepest_inside_then_the_one_with_the_best_worst() -> None:
    #: one parameter, a plateau from 20 to 60 with its best score at its edge
    wide = _surface(
        lambda s: PEAK if s == (20,) else PASS if s[0] in range(20, 61) else FAIL, SEVEN
    )
    assert list(plateau.depths((SEVEN,), wide).values()) == [0, 1, 2, 3, 2, 1, 0]
    chosen = plateau.choose((SEVEN,), wide)
    assert chosen.setting == (40,) and chosen.depth == 3 and chosen.floor == wide[40,].t
    #: two centres as deep: the one whose worst neighbour is better, though the other is
    #: the higher score and the first in order
    edges: dict[Setting, str] = {(30,): "0.011", (40,): "0.020", (50,): "0.012", (60,): "0.012"}
    two = _surface(lambda s: edges.get(s, FAIL), SEVEN)
    chosen = plateau.choose((SEVEN,), two)
    assert plateau.depths((SEVEN,), two)[40,] == plateau.depths((SEVEN,), two)[50,] == 2
    assert chosen.setting == (50,) and chosen.floor == two[50,].t and chosen.depth == 2
    assert (two[40,].t or 0) > (two[50,].t or 0) > (two[30,].t or 0)
    #: as deep and as good: the first setting in order, whatever order they came in
    level = _surface(lambda s: PASS if 20 <= s[0] <= 50 else FAIL, SEVEN)
    assert plateau.choose((SEVEN,), level).setting == (30,)
    assert plateau.choose((SEVEN,), dict(reversed(level.items()))).setting == (30,)


def test_a_setting_never_tried_and_the_grids_own_edge_are_no_plateau() -> None:
    grid, level = (FIVE, FIVE), _surface(PASS, FIVE, FIVE)
    assert plateau.depths(grid, level)[30, 30] == 3 and plateau.depths(grid, level)[10, 30] == 1
    assert plateau.choose(grid, level).setting == (30, 30), "the edge is where the trying ended"
    #: a neighbour that failed breaks it, at a corner as at a side, and two steps off as one
    for hole, left in (((20, 20), 1), ((30, 20), 1), ((10, 10), 2), ((30, 10), 2)):
        failed = plateau.depths(grid, level | {hole: _verdict(FAIL, "hole")})
        untried = plateau.depths(grid, {s: v for s, v in level.items() if s != hole})
        assert failed[30, 30] == untried[30, 30] == left and hole not in untried
    #: a passing edge with no room beside it: the best on a slope still rising, not a plateau
    slope = plateau.choose((FIVE,), _surface(lambda s: PASS if s[0] >= 40 else FAIL, FIVE))
    assert not slope.passed and slope.depth == 1
    #: failures left off the surface are settings never tried: nothing is drawn together
    combs = _surface(lambda s: PASS if s[0] in (20, 40, 60) else FAIL, SEVEN)
    kept = {s: v for s, v in combs.items() if v.passed}
    assert plateau.depths((SEVEN,), kept) == dict.fromkeys(kept, 1)
    assert not plateau.choose((SEVEN,), kept).passed and not plateau.choose((SEVEN,), combs).passed
    #: steps are the grid's own, on exact numbers: 10 to 11 is a step, uneven steps too
    exact = (10, 11, Decimal("12.1"), Decimal("30"), 33)
    fine: dict[Setting, Verdict] = {(v,): _verdict(PASS, str(v)) for v in exact}
    chosen = plateau.choose((exact,), fine)
    assert chosen.setting == (Decimal("12.1"),) and chosen.depth == 3


def test_a_grid_or_a_surface_that_cannot_show_a_true_plateau_is_refused() -> None:
    line, big = _surface(PASS, FIVE), Decimal("1e30")
    refused: list[tuple[str, Grid, dict[Setting, Verdict]]] = [
        ("one parameter or more", (), line),
        ("no settings", (FIVE,), {}),
        ("three values or more", (FIVE, (10, 20)), line),
        ("three values or more", ((10,),), line),
        ("above nothing", ((0, 10, 20),), line),
        ("above nothing", ((-3, -2, -1),), line),
        ("a tenth apart", ((10, 20, 21, 30),), line),
        ("a tenth apart", ((30, 20, 10),), line),
        ("a tenth apart", ((10, 10, 20),), line),
        ("a tenth apart", ((Decimal("3"), Decimal("3.2"), Decimal("4")),), line),
        ("a tenth apart", ((big, Decimal("1" + "09" + "9" * 28), 2 * big),), line),
        ("exact decimals", ((10, 20.5, 30),), line),  # type: ignore[list-item]
        ("exact decimals", ((True, 2, 3),), line),
        ("exact decimals", ((10, 20, Decimal("Infinity")),), line),
        ("not a setting of the grid", (FIVE,), line | {(60,): _verdict(PASS)}),
        ("not a setting of the grid", (FIVE,), line | {(30, 30): _verdict(PASS)}),
        ("not a setting of the grid", (FIVE,), {(float(v),): x for (v,), x in line.items()}),  # type: ignore[misc]
        ("a cell of its own", (FIVE,), line | {(30,): line[40,]}),
        ("one line and window", (FIVE,), line | {(30,): _verdict(PASS, symbol="ISF")}),
        ("one line and window", (FIVE,), line | {(30,): _verdict(PASS, days=(0, 8))}),
        ("one line and window", (FIVE,), line | {(30,): _verdict(PASS, days=(1, 9))}),
    ]
    for why, grid, surface in refused:
        with pytest.raises(ValueError, match=why):
            plateau.choose(grid, surface)
    with pytest.raises(ValueError, match="a tenth apart"):
        plateau.depths(((10, 20, 21),), line)
    for field in ("code", "data"):
        key = Key(line[30,].key.cell, **{"code": "code", "data": "data", field: "other"})
        with pytest.raises(ValueError, match="one code and bars"):
            plateau.choose((FIVE,), line | {(30,): rung.verdict(key, line[30,].trades)})


def test_the_rung_passes_a_setting_inside_a_plateau_and_fails_one_on_a_peak() -> None:
    #: L17: plateau judged on a rule's variants, a FIXED rule NOT APPLICABLE
    tried = _surface(_square, SEVEN, SEVEN)
    inside, peak = (plateau.Surface((SEVEN, SEVEN), tried, own) for own in ((30, 30), (60, 60)))
    assert plateau.judged(inside)[0] is Answer.PASS and plateau.judged(peak)[0] is Answer.FAIL
    assert "1 steps deep among 49 tried, the centre (30, 30) 2 deep" in plateau.judged(peak)[1]
    with pytest.raises(ValueError, match="not tried"):
        plateau.judged(plateau.Surface((SEVEN, SEVEN), tried, (15, 30)))
    book = rulebook.specs()
    for ranged in ("donchian_channel_breakout", "donchian_channel_breakout[entry.n=40,exit.n=80]"):
        with pytest.raises(ValueError, match="never FIXED"):
            plateau.Fixed(ranged, book)  #: a ranged row, or one setting of it: a lone peak
    rule = "donchian_channel_breakout"  #: built from the variants: a planted edge goes forward
    firsts = {v.spec.name: _verdict(PASS, v.spec.name) for v in variants.variants(book[rule])}
    edge, corner = (plateau.of(r, book, firsts) for r in (rule, f"{rule}[entry.n=40,exit.n=80]"))
    assert isinstance(edge, plateau.Surface) and isinstance(corner, plateau.Surface)
    assert (edge.own, corner.own, len(edge.tried)) == ((20, 20), (40, 80), 12)
    assert [plateau.judged(s)[0] for s in (edge, corner)] == [Answer.PASS, Answer.FAIL]
    assert plateau.of("breakout_20_10", book, {}) == plateau.Fixed("breakout_20_10", book)
    for unmade in (f"{rule}[entry.n=41,exit.n=80]", "nosuch[entry.n=1]"):
        with pytest.raises(ValueError, match="no variant is called"):
            plateau.of(unmade, book, firsts)
    fixed = plateau.judged(plateau.Fixed("breakout_20_10", book))
    assert fixed[0] is Answer.PASS and fixed[1].startswith("NOT APPLICABLE: breakout_20_10")
    row: dict[str, object] = {"answer": "PASS", "unrun": {}}
    one = Cell("r", line_of("VUSA"), DAY, DAY)
    for given, goes in ((inside, True), (peak, False), (plateau.Fixed("r", {}), True)):
        said, _ = verdict._plateaued(one, (), {}, _verdict(PASS), given)
        row["every"] = said is Answer.PASS
        assert verdict.goes(row) is goes, f"an edge or a fixed rule goes forward: {given}"


def test_the_verdict_builds_the_plateau_itself_from_the_rules_variants_on_the_cells_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    #: L17 wired: with no surface handed in, the verdict builds one. A FIXED rule is NOT
    #: APPLICABLE; a setting that failed its first rung is 0 deep, no neighbour run for it; one
    #: that passed has every variant of its row run on its own line and window, for real
    rule, isf = "donchian_channel_breakout", next(one for one in LINES if one.symbol == "ISF")
    own = _walk(3, 0, 0, days=3100)[-2400:]
    c = Cell(rule, isf, own[0].day, own[-1].day)
    won, lost = _verdict(PASS, rule), _verdict(FAIL, rule)  #: the cell's own first rung
    monkeypatch.setattr(cell, "STRATEGIES", strategy.STRATEGIES)  #: the real rules, run for real
    asked: list[Cell] = []
    ready = verdict.ready

    def told(c: Cell, *rest: Any) -> Verdict:
        asked.append(c)
        return ready(c, *rest)

    monkeypatch.setattr(verdict, "ready", told)
    fixed = verdict._plateaued(replace(c, strategy="breakout_20_10"), own, {}, won, None)
    assert fixed[0] is Answer.PASS and fixed[1].startswith("NOT APPLICABLE: breakout_20_10")
    failed = verdict._plateaued(c, own, {}, lost, None)
    assert failed == (Answer.FAIL, f"{_deep(0, 1)} the centre (20, 20) 0 deep; 2 asked")
    assert asked == []
    passed = verdict._plateaued(c, own, {}, won, None)
    names = [v.spec.name for v in variants.variants(rulebook.specs()[rule])]
    assert [(a.strategy, a.line, a.start, a.end) for a in asked] == [
        (name, isf, c.start, c.end) for name in names
    ]
    assert passed == (Answer.THIN, "THIN: its own setting (20, 20) made 29 trades")  #: LAD-06
    monkeypatch.setattr(verdict, "ready", lambda *_: (_ for _ in ()).throw(ValueError("no bar")))
    assert verdict._plateaued(c, own, {}, won, None) == (
        Answer.FAULT,
        "the plateau could not be judged: no bar",
    )


def _deep(depth: int, tried: int) -> str:
    return f"its setting {depth} steps deep among {tried} tried,"


def test_the_plateau_rung_picks_nothing_so_its_variants_cost_no_trial_and_a_lone_peak_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    #: O95 I8 (B6, docs/DECISIONS.md): the cell's setting is its author's, written before any
    #: result; its variants can only fail it, so, like a fold, they are no trial of the set.
    #: Driven with no surface handed in: a plateau around the setting PASSes, a lone peak FAILs
    rule, book = "donchian_channel_breakout", rulebook.specs()
    c = Cell(rule, line_of("VUSA"), DAY, DAY + timedelta(days=9))
    assert ladder.names(c) == [trials.name(c)]
    setting = {v.spec.name: v.setting for v in variants.variants(book[rule])}
    for edge, answer in ((PASS, Answer.PASS), (FAIL, Answer.FAIL)):
        gains = {name: PASS if s == (20, 20) else edge for name, s in setting.items()}
        monkeypatch.setattr(
            verdict, "ready", lambda one, *_, g=gains: _verdict(g[one.strategy], one.strategy)
        )
        said = verdict._plateaued(c, (), {}, _verdict(PASS, rule), None)
        assert said[0] is answer, said


def test_a_plateau_whose_own_setting_is_thin_answers_thin_never_fail() -> None:
    #: LAD-06: too few trades at the cell's own setting could not have passed it, so not fail it
    tried = _surface(_square, SEVEN, SEVEN) | {(30, 30): _none("(30, 30)")}
    alone: dict[Setting, Verdict] = {(30, 30): tried[(30, 30)]}  #: as `at` lays a failed own
    for own in (tried, alone):
        answer, said = plateau.judged(plateau.Surface((SEVEN, SEVEN), own, (30, 30)))
        assert answer is Answer.THIN and said.startswith("THIN: its own setting (30, 30) made 1")
