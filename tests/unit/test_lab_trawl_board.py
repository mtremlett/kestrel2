"""The trawl's board: a plateau's centre wins after costs, a lone peak never."""

from __future__ import annotations

import gc
import json
import random
import time
import tracemalloc
import weakref
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from itertools import product
from pathlib import Path
from typing import Any

import pytest
from test_lab_plateau import (  # noqa: F401 - the fixture is used by name
    FAIL,
    PASS,
    PEAK,
    SEVEN,
    _a_rule_at_every_setting,
    _square,
    _verdict,
)
from test_lab_rung import FREE, line_of
from test_lab_rung import _walk as _prices

from desk.lines import LINES, Line
from desk.strategy import STRATEGIES
from lab import (
    basket,
    batch,
    cell,
    deflated,
    luck,
    plateau,
    presets,
    rulebook,
    rung,
    sweep,
    trawl,
    trawl_board,
    trials,
    tune,
)
from lab.cell import Cell, Key, Trade
from lab.folds import Fold, Walked
from lab.ladder_set_trawl import BOARD, TRIALS
from lab.plateau import Grid, Setting
from lab.rung import Priced, Verdict
from lab.trawl_board import Refused, Winner

TEN_YEARS = (0, 3650)
TEN_YEARS_FROM_2010 = (date(2010, 1, 1), date(2019, 12, 31))
GRID = (SEVEN, SEVEN)
SEVEN_AND_FORTY = 49  #: the grid's settings, each a trial
NINE = ((20, 30, 40), (20, 30, 40))  #: a small grid for the planted worlds
STRONG = "0.02"


def _strong(setting: Setting) -> str:
    """The plateau's edge raised to one that survives forty-nine trials of luck."""
    return STRONG if _square(setting) == PASS else _square(setting)


def _tried(days: tuple[int, int] = TEN_YEARS) -> dict[Setting, Verdict]:
    return {s: _verdict(_strong(s), str(s), days=days) for s in product(*GRID)}


def _walk(verdict: Verdict) -> Walked[Verdict]:
    return Walked((Fold(verdict, verdict),))


def _walks(verdict: Any) -> Walked[Any]:
    return Walked((Fold(verdict, verdict),))


def _judge(
    tried: dict[Setting, Verdict], walk: trawl_board.Walk, again: trawl_board.Rerun
) -> Winner | Refused:
    return trawl_board.judge("row", GRID, tried, SEVEN_AND_FORTY, walk, again)


def test_a_lone_peak_is_never_a_winner_and_the_plateau_centre_is(tmp_path: Path) -> None:
    tried = _tried()
    best = max(tried, key=lambda s: tried[s].t or 0)
    assert best == (60, 60), "the planted peak is the best score on the grid"
    won = trawl_board.judge("row", GRID, tried, SEVEN_AND_FORTY, _walk, lambda v: v)
    assert (
        isinstance(won, Winner)
        and won.trials == SEVEN_AND_FORTY
        and won.setting == ("30", "30")
        and won.depth == 2
    )
    assert won.rule == "(30, 30)" and won.line == "VUSA.LSE" and won.chance >= 0.9
    assert won.yearly <= 2 and won.worst_in == won.worst_out != None  # noqa: E711
    peak = {s: v for s, v in tried.items() if not all(v in (20, 30, 40) for v in s)}
    alone = trawl_board.judge("row", GRID, peak, SEVEN_AND_FORTY, _walk, lambda v: v)
    assert isinstance(alone, Refused) and "no plateau" in alone.reason
    trawl_board.write(
        tmp_path / "w.json", [won, replace(alone, row="two"), replace(alone, row="three")]
    )
    board = json.loads((tmp_path / "w.json").read_text(encoding="utf-8"))
    assert [w["setting"] for w in board["winners"]] == [["30", "30"]]
    assert [r["row"] for r in board["refused"]] == ["two", "three"]


def test_the_board_names_the_code_that_made_it(tmp_path: Path) -> None:
    won = _judge(_tried(), _walk, lambda v: v)
    assert isinstance(won, Winner)
    trawl_board.write(tmp_path / "w.json", [won])
    board = json.loads((tmp_path / "w.json").read_text(encoding="utf-8"))
    assert board["code"] == cell.LOADED and [w["setting"] for w in board["winners"]] == [
        ["30", "30"]
    ]


def test_a_board_with_a_pair_twice_is_refused_naming_that_pair(tmp_path: Path) -> None:
    won = _judge(_tried(), _walk, lambda v: v)
    board = [replace(won, row=name) for name in ("a", "b", "c", "d")] + [replace(won, row="z")] * 2
    with pytest.raises(ValueError, match=r"twice.*VUSA\.LSE/z") as caught:
        trawl_board.write(tmp_path / "x.json", board)
    assert "VUSA.LSE/a" not in str(caught.value)


def test_a_board_of_a_hundred_thousand_pairs_is_written_in_seconds(tmp_path: Path) -> None:
    lost: list[Winner | Refused] = [Refused("L", str(n), "no plateau") for n in range(100_000)]
    began = time.monotonic()
    trawl_board.write(tmp_path / "x.json", lost)
    assert time.monotonic() - began < 5
    with pytest.raises(ValueError, match=r"twice.*L/7\b"):
        trawl_board.write(tmp_path / "y.json", [*lost, lost[7]])


def test_a_centre_over_the_flag_or_a_bad_fold_or_a_changed_engine_is_refused() -> None:
    same = _tried()
    for days, said in (((0, 100), "yearly"), (TEN_YEARS, "worst fold")):
        walk = _walk if said == "yearly" else _weak()
        out = _judge(_tried(days), walk, lambda v: v)
        assert isinstance(out, Refused) and said in out.reason, out
    many = trawl_board.judge("row", GRID, same, 10**6, _walk, lambda v: v)
    assert isinstance(many, Refused) and "deflated" in many.reason, many
    with pytest.raises(ValueError, match="trials for 49 settings"):
        trawl_board.judge("row", GRID, same, 3, _walk, lambda v: v)
    weaker = replace(same[30, 30], trades=same[30, 30].trades[1:])
    out = _judge(same, _walk, lambda _: weaker)
    assert isinstance(out, Refused) and "engine" in out.reason


def _weak() -> trawl_board.Walk:
    failing = _verdict(FAIL, "x", days=TEN_YEARS)
    return lambda v: Walked((Fold(v, v), Fold(v, failing)))


def _world(symbol: str, mean: float, seed: int, rule: str = "r") -> Verdict:
    """Ten years of one trade a weekday, each gaining `mean` and a spread of 0.01 (a daily Sharpe
    of mean over that, so 0.0005 is a yearly 0.8): the same book at every setting of its line."""
    rng = random.Random(seed)  # noqa: S311 - a planted world, never a secret
    days = [date(2010, 1, 1) + timedelta(n) for n in range(10 * 365)]
    priced = tuple(
        Priced(
            Trade(d, d),
            1,
            Decimal(1),
            1 + Decimal(f"{rng.gauss(mean, 0.01):.5f}"),
            FREE,
            (d, d),
            None,
        )
        for d in days
        if d.weekday() < 5
    )
    key = Key(Cell(rule, line_of(symbol), days[0], days[-1]), "code", "data")
    return rung.verdict(key, priced)


def _at_each(book: Verdict) -> dict[Setting, Verdict]:
    """The same book as each setting's own cell (a setting has a cell of its own)."""
    return {
        s: replace(book, key=replace(book.key, cell=replace(book.key.cell, strategy=str(s))))
        for s in product(*NINE)
    }


def _generic(means: list[float], trials: int = 1680) -> Winner | Refused:
    """A rule's lines, one per mean, pooled at the family's `trials`."""
    by_line = {
        line: _at_each(_world(line.symbol, mean, n))
        for n, (line, mean) in enumerate(zip(LINES, means, strict=False))
    }
    return _pooled(NINE, by_line, trials)


def _pooled(
    grid: Grid, by_line: Mapping[Line, Mapping[Setting, Verdict]], trials: int
) -> Winner | Refused:
    """The lines pooled through the board's one pool, each read back as it was judged."""
    pool = trawl_board.Pool(lambda line, want: {s: by_line[line][s] for s in want})
    for line, tried in by_line.items():
        pool.add(line, tried)
    return trawl_board.generic_pooled("row", grid, pool, trials, lambda v: v)


def test_a_planted_edge_wins_pooled_by_the_five_checks_and_no_edge_never_does() -> None:
    won = _generic([0.0005] * 4)
    assert isinstance(won, Winner) and won.kind == trawl_board.GENERIC and won.line == "ALL"
    assert won.trials == 1680 and won.lines == 4 and won.worst_out is None, won
    for seed_mean in (0.0, -0.0005):
        lost = _generic([seed_mean] * 4)
        assert isinstance(lost, Refused) and "five checks" in lost.reason, lost
    thin = _generic([0.00022] * 4)
    assert isinstance(thin, Refused) and "'luck': 'DOUBT'" in thin.reason, thin
    isf = {s: _verdict(_strong(s), str(s), "ISF", (0, 7300)) for s in _tried()}
    day = _pooled(GRID, {line_of("VUSA"): _tried(), line_of("ISF"): isf}, 49)
    assert isinstance(day, Refused) and "'years': 'THIN'" in day.reason, day  # one day's trades
    with pytest.raises(ValueError, match="trials for 9 settings"):
        _generic([0.0005] * 4, 3)
    with pytest.raises(ValueError, match="1 lines pooled"):
        _generic([0.0005])


def test_a_setting_earning_a_little_on_each_line_is_generic_and_one_carried_by_a_line_is_not() -> (
    None
):
    little = _generic([0.00022] * 20)  # a little on each of twenty lines
    assert isinstance(little, Winner) and little.lines == 20, little


def test_a_setting_winning_on_one_line_is_never_generic() -> None:
    one = _generic([0.003] + [0.00005] * 19)  # all on the first
    assert isinstance(one, Refused) and one.reason.endswith(
        f"carried by {LINES[0].symbol}.{LINES[0].venue}"
    ), one


def test_a_finished_pass_reads_back_as_each_rows_surface_on_each_line(tmp_path: Path) -> None:
    book = {"faber_tactical": rulebook.specs()["faber_tactical"]}
    one, two = Line("AAA", "US", "USD", 1), Line("BBB", "US", "USD", 1)
    cells = trawl.plan(book, presets.Preset.QUICK, (one, two), *TEN_YEARS_FROM_2010).cells
    (tmp_path / "US").mkdir()
    rows = [
        {"cell": batch.row(c), "code": cell.LOADED, "data": "d", "bars": 9, "trades": []}
        for c in cells[one]
    ]
    rows[len(presets.Overlay) * 2] = {
        "cell": batch.row(cells[one][len(presets.Overlay) * 2]),
        "code": cell.LOADED,
        "error": "ValueError: no bar",
    }
    text = "".join(f"{json.dumps(row)}\n" for row in rows)  # as the pass's worker kept them
    (tmp_path / "US" / "AAA.jsonl").write_text(text, encoding="utf-8")  # BBB's worker died
    read = trawl_board.laid(
        lambda line: trawl_board.outcomes(sweep.journal(tmp_path, line)),
        cells,
        book,
        lambda r: _verdict(PASS, r.key.cell.strategy),
    )
    assert list(read.tried) == [  # each stop is its own surface, the setting's own exit first
        (f"faber_tactical{stop}", "AAA.US")
        for stop in ("", *(f"|{block}" for block, _ in presets.STOP_BLOCKS.values()))
    ]
    surface = read.tried["faber_tactical", "AAA.US"]
    assert {s: v.key.cell.strategy for s, v in surface.items()} == {
        (8,): "faber_tactical[entry+exit.n=8]",
        (10,): "faber_tactical[entry+exit.n=10]",
    }
    assert read.failed[0] == "faber_tactical[entry+exit.n=12] on AAA.US: ValueError: no bar"
    assert len(read.failed) == 1 + len(cells[two])
    assert all("BBB.US: never ran" in f for f in read.failed[1:])


def test_a_cell_kept_under_other_code_is_named_never_judged() -> None:
    book = {"faber_tactical": rulebook.specs()["faber_tactical"]}
    line = Line("AAA", "US", "USD", 1)
    todo = trawl.plan(book, presets.Preset.QUICK, (line,), *TEN_YEARS_FROM_2010).cells[line][:1]
    old = {"cell": batch.row(todo[0]), "code": "old", "data": "d", "bars": 9, "trades": []}
    read = trawl_board.laid(
        lambda _: {tuple(batch.row(todo[0])): old},
        {line: todo},
        book,
        lambda _r: _verdict(PASS, "x"),
    )
    assert not read.tried
    assert read.failed == (f"{todo[0].strategy} on AAA.US: kept under other code old",)


def test_a_kept_cell_reads_back_on_the_board_as_the_batch_ran_it(tmp_path: Path) -> None:
    book = {"faber_tactical": rulebook.specs()["faber_tactical"]}
    line = Line("AAA", "US", "USD", 1)
    cells = trawl.plan(book, presets.Preset.QUICK, (line,), *TEN_YEARS_FROM_2010).cells
    kept = {
        "cell": batch.row(cells[line][0]),
        "code": cell.LOADED,
        "data": "d",
        "bars": 9,
        "trades": [],
    }
    (tmp_path / "US").mkdir()
    (tmp_path / "US" / "AAA.jsonl").write_text(json.dumps(kept) + "\n", encoding="utf-8")
    seen: list[object] = []

    def judge(record: object) -> Verdict:
        seen.append(record)
        return _verdict(PASS, "x")

    trawl_board.laid(
        lambda one: trawl_board.outcomes(sweep.journal(tmp_path, one)),
        {line: cells[line][:1]},
        book,
        judge,
    )
    assert seen == [batch.record(cells[line][0], kept)]


def test_a_lines_winner_chooses_its_plateau_once(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[int] = []
    real = plateau.choose

    def counted(grid: Grid, tried: Mapping[Setting, Verdict]) -> plateau.Chosen:
        asked.append(1)
        return real(grid, tried)

    monkeypatch.setattr(plateau, "choose", counted)
    won = trawl_board.judge("row", GRID, _tried(), SEVEN_AND_FORTY, _walk, lambda v: v)
    assert isinstance(won, Winner) and won.setting == ("30", "30") and len(asked) == 1


class _Held(trawl_board.Pool):
    """The board before the cut: every line's verdicts held whole beside the pool."""

    def __init__(self, again: Any) -> None:
        super().__init__(again)
        self.kept: list[tuple[Line, Mapping[Setting, Verdict]]] = []

    def add(self, line: Line, surface: Mapping[Setting, Verdict]) -> None:
        super().add(line, surface)
        self.kept.append((line, surface))

    def carried(self, setting: Setting) -> tuple[str, Verdict]:
        each = {f"{n.symbol}.{n.venue}": s[setting] for n, s in self.kept}
        carrier = max(each, key=lambda n: (each[n].t is not None, each[n].t or 0))
        return carrier, basket.pool([v for n, v in each.items() if n != carrier])

    def pooled(self) -> dict[Setting, Verdict]:
        return {s: basket.pool([k[s] for _, k in self.kept]) for s in self.kept[0][1]}


def test_the_board_read_back_from_the_winners_journals_is_the_same_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book, planned, register, kept, taken = _pass(tmp_path, monkeypatch)
    names = [line.symbol for line in planned.cells]

    def crowned(_: Any = None) -> Any:
        return (
            lambda r: _world(
                r.key.cell.line.symbol,
                0.0004,
                names.index(r.key.cell.line.symbol),
                r.key.cell.strategy,
            ),
            _walks,
            lambda v: v,
            lambda _l: (_walks, lambda v: v),
        )

    reads: Counter[Path] = Counter()
    real = trawl_board.outcomes
    monkeypatch.setattr(trawl_board, "outcomes", lambda p: (reads.update([p]), real(p))[1])
    trawl.board(book, planned.cells, register, kept, crowned(), (), taken)
    pooled_way, twice = (tmp_path / BOARD).read_bytes(), dict(reads)
    reads.clear()
    monkeypatch.setattr(trawl_board, "Pool", _Held)
    trawl.board(book, planned.cells, register, kept, crowned(), (), taken)
    assert pooled_way == (tmp_path / BOARD).read_bytes()
    assert json.loads(pooled_way)["generic"], "a winning pooled row is the one that reads back"
    stops = {c.strategy.partition("|")[2] for cells in planned.cells.values() for c in cells}
    assert set(reads.values()) == {1}  # held whole: each journal read once
    # pooled: its spread, then each line's t at the centre, the rest pooled again and its spread
    assert sorted(twice.values()) == [1 + 2 * len(stops)] + [1 + 4 * len(stops)] * 3


def _pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """A quick pass run and its journals kept: the book, plan, register, journals, lines taken."""
    monkeypatch.setattr(cell, "STRATEGIES", STRATEGIES)  # the five, not the file's any-rule double
    book = {"faber_tactical": rulebook.specs()["faber_tactical"]}
    lines, register, kept = (
        tuple(line_of(s) for s in ("VUSA", "ISF", "EQQQ", "VUAG")),
        tmp_path / TRIALS,
        tmp_path / "quick",
    )
    earns = _prices(7, 0.012)
    planned = trawl.plan(book, presets.Preset.QUICK, lines, earns[0].day, earns[-1].day)
    trials.start(register)
    done: tune.Report[Line] = tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)
    trawl.run(planned, presets.Preset.QUICK, register, tmp_path, tmp_path, lambda *_: done)
    for line, cells in planned.cells.items():
        sweep.journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
        batch.run(cells, lambda _line: earns, sweep.journal(kept, line))
    return book, planned, register, kept, {f"{line.symbol}.{line.venue}" for line in lines}


def test_the_board_step_keeps_only_each_lines_journal_path_after_pooling_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Judging a new line finds no verdict of an earlier line alive: each is pooled and let go."""
    book, planned, register, kept, taken = _pass(tmp_path, monkeypatch)
    lines = tuple(planned.cells)
    held: dict[str, list[weakref.ref[Verdict]]] = {}
    alive: list[int] = []

    def passes(record: Any) -> Verdict:
        symbol = record.key.cell.line.symbol
        if symbol not in held:  # a line's first cell: every earlier line is pooled by now
            gc.collect()
            alive.append(sum(r() is not None for refs in held.values() for r in refs))
        seed = list(held).index(symbol) if symbol in held else len(held)  #: read back the same
        made = _world(symbol, 0.0004, seed, record.key.cell.strategy)
        held.setdefault(symbol, []).append(weakref.ref(made))
        return made

    crowned = (passes, _walks, lambda v: v, lambda _l: (_walks, lambda v: v))
    trawl.board(book, planned.cells, register, kept, crowned, (), taken)
    assert alive == [0] * len(lines)
    board = json.loads((tmp_path / BOARD).read_text(encoding="utf-8"))
    assert [(w["line"], w["kind"]) for w in board["generic"]] == [("ALL", "generic")]


def _reading(short: dict[Setting, Verdict]) -> trawl_board.Pool:
    """A pool whose lines read back as `short`, whatever was judged."""
    return trawl_board.Pool(lambda _line, _settings: short)


def test_a_settings_pool_gives_the_boards_figures_from_running_totals_and_stays_one_size() -> None:
    """The pool keeps each setting's figures, never a line's trades: 120 lines peak as 40 do, and
    each setting's pooled verdict and the generic row are the slow way's (`basket.pool`), its chance
    beyond luck and yearly Sharpe the ones `deflated` reads from every gain."""
    books = [_world("VUSA", 0.0008, seed) for seed in range(3)]
    books = [
        rung.verdict(b.key, (replace(b.trades[0], stopped=Decimal("-0.02")), *b.trades[13::13]))
        for b in books
    ]
    lines = [replace(LINES[0], symbol=f"L{n:03}") for n in range(120)]
    every = set(_at_each(books[0]))

    def again(line: Line, settings: Any) -> dict[Setting, Verdict]:  # fresh, as a journal's read
        book = books[int(line.symbol[1:]) % 3]
        fresh = replace(book, trades=tuple(replace(p) for p in book.trades))
        return {s: v for s, v in _at_each(fresh).items() if s in settings}

    def peak(n: int) -> tuple[int, trawl_board.Pool, dict[Setting, Verdict]]:
        pool = trawl_board.Pool(again)
        gc.collect()
        tracemalloc.start()
        for line in lines[:n]:
            pool.add(line, again(line, every))
        pooled = pool.pooled()
        top = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        return top, pool, pooled

    small, pool, pooled = peak(40)
    assert peak(120)[0] < small * 1.1
    by_line = {f"{n.symbol}.{n.venue}": again(n, every) for n in lines[:40]}
    slow = {s: basket.pool([by_line[n][s] for n in sorted(by_line)]) for s in every}
    assert {s: replace(v, trades=()) for s, v in slow.items()} == pooled
    said = trawl_board.generic_pooled("row", NINE, pool, 1680, lambda v: v)
    assert isinstance(said, Refused) and "yearly Sharpe 2.02" in said.reason  # over the flag
    centre = plateau.choose(NINE, slow)
    whole = deflated.read(luck.correct([slow[centre.setting]], 1679), None)[0]
    figures = pool.figures(centre.setting)
    mine = (
        trawl_board.chance(centre.verdict, figures, 1680),
        trawl_board.yearly(centre.verdict, figures),
    )
    assert mine == pytest.approx((whole.deflated, whole.yearly))
    for short in ({}, {s: replace(v, trades=v.trades[1:]) for s, v in by_line["L000.LSE"].items()}):
        other = _reading(short)  # read back other than judged
        other.add(lines[0], by_line["L000.LSE"])
        with pytest.raises(ValueError, match="read back"):
            other.pooled()
