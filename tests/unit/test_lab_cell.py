"""The ladder's unit of work: one strategy on one line over one window. Its trades are the
desk's own decisions, from the grid engine or, where that refuses, from the desk's own; it
cannot see a bar after its window, and its key moves when the code or the bars it read
move, and only then."""

from __future__ import annotations

import inspect
import os
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from test_strategy import GOLDEN, _jumpy, _walk

from desk import strategy
from desk.lines import LINES, STAMP_DUTY, Line
from desk.store import Bar
from desk.strategy import Action
from lab import cell, grid, grid_search, rulebook, spec
from lab.block_trend import AdxOver
from lab.cell import Cell, Trade, key
from lab.presets import STOP_BLOCKS

START = date(2020, 1, 1)
AAPL = next(line for line in LINES if line.symbol == "AAPL")
#: breakout_20_10, worked out in test_strategy: buys on bar 21, sells on bar 23
SHAPE = [10] * 20 + [10.4, 11, 11, 9.4, 9.4]


def _bars(closes: Sequence[float | int]) -> tuple[Bar, ...]:
    half, prices = Decimal("0.5"), [Decimal(str(value)) for value in closes]
    return tuple(Bar(_day(n), p, p + half, p - half, p, 1) for n, p in enumerate(prices))


def _day(n: int) -> date:
    return START + timedelta(n)


def _cell(first: int, last: int, name: str = "breakout_20_10") -> Cell:
    return Cell(name, AAPL, _day(first), _day(last))


def test_a_cell_names_a_real_strategy_a_real_line_and_a_window() -> None:
    with pytest.raises(ValueError, match="no strategy"):
        Cell("best_ever", AAPL, _day(0), _day(9))
    with pytest.raises(TypeError, match="str 'AAPL'"):
        Cell("breakout_20_10", "AAPL", _day(0), _day(9))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="ends before it starts"):
        _cell(9, 8)
    assert _cell(9, 9).end == _day(9)
    assert not hasattr(_cell(9, 9), "symbol")
    #: one symbol can be two companies: a cell names its line, venue and all, and a line of
    #: the research list need not be one of the twenty
    boeing, bae = Line("BA", "US", "USD", 1), Line("BA", "LSE", "GBP", 1, STAMP_DUTY)
    cells = [Cell("breakout_20_10", line, _day(0), _day(9)) for line in (boeing, bae)]
    assert cells[0] != cells[1] and [c.line.venue for c in cells] == ["US", "LSE"]
    assert replace(cells[1], end=_day(12)) == Cell("breakout_20_10", bae, _day(0), _day(12))


def test_its_trades_are_the_desks_own_decisions() -> None:
    bars = _bars(SHAPE * 3)
    for name in strategy.STRATEGIES:
        record = cell.run(_cell(0, len(bars) - 1, name), bars)
        acted = [
            (d.day, d.action)
            for d in strategy.decide({"AAPL": bars})
            if d.strategy == name and d.action is not Action.HOLD
        ]
        paired = [(t.bought, Action.BUY) for t in record.trades]
        paired += [(t.sold, Action.SELL) for t in record.trades if t.sold is not None]
        assert sorted(paired) == acted, name
    record = cell.run(_cell(0, len(bars) - 1), bars)
    assert record.trades == tuple(Trade(_day(n), _day(n + 2)) for n in (21, 46, 71))
    with pytest.raises(ValueError, match="oldest first"):
        cell.run(_cell(0, 24), bars[1:2] + bars[:1] + bars[2:])


def test_the_grid_answers_and_the_desk_decides_what_it_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    desk, asked = strategy._run, [0]

    def counted(name: str, *rest: Any) -> Any:
        asked[0] += 1
        return desk(name, *rest)

    monkeypatch.setattr("lab.cell._run", counted)
    series_asked = (("walk 1", _walk(1, 1200), 0), ("jumpy 10", _jumpy(10), 1))
    for series, kind, desks in (*series_asked, ("jumpy 332", _jumpy(332), 2)):
        for name, days in GOLDEN[series].items():
            record = cell.run(Cell(name, AAPL, kind[0].day, kind[-1].day), kind)
            found = [t.bought for t in record.trades]
            found += [t.sold for t in record.trades if t.sold is not None]
            assert sorted(found) == [kind[int(n)].day for n in days.split()], (series, name)
        #: the grid answers every rule on the walk; on each jumpy series a close sits
        #: exactly on a Supertrend band, and that one cell is the desk's own engine's
        assert asked[0] == desks, series
    for seed in (10, 332):
        with pytest.raises(grid.TooClose):
            grid.held("supertrend_10_3", grid.prices(_jumpy(seed)))
    #: only a refusal goes to the desk's engine: a fault in the grid is never hidden by it
    monkeypatch.setattr(grid, "RULES", {})
    with pytest.raises(KeyError):
        cell.run(Cell("trend_50_200", AAPL, START, _walk(1, 300)[-1].day), _walk(1, 300))
    assert asked[0] == 2


def test_a_refused_cell_runs_its_one_rule_and_holds_what_the_desk_decides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S9: where the grid refuses, only the cell's own rule is run on the desk's engine, never
    all five, built as `decide` builds it (no rule book read), and it holds after each bar what
    that rule's decisions in `decide` say."""
    bars = _jumpy(10)
    whole = strategy.decide({AAPL.symbol: bars})
    ran: list[str] = []
    desk = strategy._run

    def counted(name: str, *rest: Any) -> Any:
        ran.append(name)
        return desk(name, *rest)

    def refused(*_: Any) -> Any:
        raise grid.TooClose("planted")

    def unread(name: str) -> Any:
        raise AssertionError(f"the rule book read for the desk's own {name}")

    monkeypatch.setattr("lab.cell._run", counted)
    monkeypatch.setattr(grid, "held", refused)
    monkeypatch.setattr(rulebook, "rule", unread)  #: the five are built as `decide` builds them
    for name in strategy.STRATEGIES:
        held: list[bool] = []
        for decision in (d for d in whole if d.strategy == name):
            was = held[-1] if held else False
            held.append({Action.BUY: True, Action.SELL: False}.get(decision.action, was))
        ran.clear()
        assert cell._held(Cell(name, AAPL, bars[0].day, bars[-1].day), bars) == held, name
        assert ran == [name], name


def test_a_trade_belongs_to_the_window_it_was_bought_in() -> None:
    bars = _bars(SHAPE)
    assert cell.run(_cell(22, 24), bars).trades == ()
    assert cell.run(_cell(21, 22), bars).trades == (Trade(_day(21), None),)
    assert cell.run(_cell(0, 24), bars).trades == (Trade(_day(21), _day(23)),)
    assert cell.run(_cell(21, 22), bars).bars == 2


def test_the_history_before_the_window_warms_the_rule() -> None:
    #: the window holds only the breakout itself; the twenty bars before it are what it beats
    assert cell.run(_cell(21, 24), _bars(SHAPE)).trades == (Trade(_day(21), _day(23)),)


def test_a_bar_after_the_window_changes_nothing() -> None:
    bars = _bars(SHAPE)
    record = cell.run(_cell(0, 21), bars)
    later = bars[:22] + tuple(replace(b, close=b.close * 3) for b in bars[22:])
    assert cell.run(_cell(0, 21), later) == record
    assert cell.run(_cell(0, 21), bars[:22]) == record


def test_the_data_version_moves_with_any_bar_it_read() -> None:
    bars = _bars(SHAPE)
    before = cell.run(_cell(21, 24), bars).key
    one, seven = bars[0], Decimal(7)
    moved = (replace(one, open=seven), replace(one, high=seven), replace(one, low=seven))
    for first in (*moved, replace(one, close=seven)):
        assert cell.run(_cell(21, 24), (first,) + bars[1:]).key.data != before.data, first
    early = (replace(bars[0], volume=2, day=_day(-1)),) + bars[1:]
    assert cell.run(_cell(21, 24), early).key.data != before.data
    assert cell.run(_cell(21, 24), bars[1:]).key.data != before.data
    assert cell.run(_cell(21, 24), bars).key == before
    assert before.code == cell.code_version()


def test_a_lines_bars_are_hashed_once_per_end_and_the_keys_are_the_same(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bars, hashed = _bars(SHAPE), list[int]()
    cells = [_cell(first, last) for last in (21, 24) for first in (0, 5, 21)]
    fresh = [cell.key(c, bars) for c in cells]  #: the memo warm
    cell._HASHED.clear()
    real = cell._data_version

    def counted(read: Sequence[Bar]) -> str:
        hashed.append(len(read))
        return real(read)

    monkeypatch.setattr(cell, "_data_version", counted)
    assert [cell.key(c, bars) for c in cells] == fresh
    assert [cell.run(c, bars).key for c in cells] == fresh
    assert sorted(hashed) == [22, 25]  #: one hash per (line, end), not per cell
    again = _bars(SHAPE)  #: other bars for the same line are hashed anew, and keyed alike
    assert [cell.key(c, again) for c in cells] == fresh and len(hashed) == 4
    moved = tuple(replace(b, close=b.close + 1) for b in bars)
    assert cell.key(cells[0], moved).data != fresh[0].data


def test_a_lines_prices_are_made_once_for_all_five_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    bars, made = _bars(SHAPE), list[int]()
    cells = [_cell(0, 24, name) for name in strategy.STRATEGIES]
    cell._PRICED.clear()
    fresh = [cell.run(c, bars) for c in cells]
    real = grid.prices

    def counted(read: Sequence[Bar]) -> Any:
        made.append(len(read))
        return real(read)

    monkeypatch.setattr(grid, "prices", counted)
    cell._PRICED.clear()
    assert [cell.run(c, bars) for c in cells] == fresh and len(strategy.STRATEGIES) == 5
    assert made == [25]  #: one making for the five, not five
    cell.run(cells[0], _bars(SHAPE))
    assert made == [25, 25]  #: other bars make them anew


def test_the_data_memo_holds_only_the_last_lines_bars() -> None:
    """Pattern 26 (EPON, 8 Dec): a worker keyed on three lines holds the third line's bars alone."""
    lines = [line for line in LINES if line.symbol != "AAPL"][:2] + [AAPL]
    books = [_bars([10] * 20 + [9 + n, 11, 12, 13, 14]) for n, _ in enumerate(lines)]
    cells = [replace(_cell(0, 24), line=line) for line in lines]
    fresh = [cell.key(c, b) for c, b in zip(cells, books, strict=True)]
    cell._HASHED.clear()
    assert [cell.key(c, b) for c, b in zip(cells, books, strict=True)] == fresh
    assert {entry[0] is books[2] for entry in cell._HASHED.values()} == {True}
    assert [cell.key(c, books[2]) for c in cells[2:]] == fresh[2:]  #: repeat keys hash once


def test_a_window_with_no_bars_is_refused() -> None:
    bars = _bars(SHAPE)
    with pytest.raises(ValueError, match="AAPL on US.*no bars"):
        cell.run(_cell(30, 40), bars)


def test_a_cell_takes_a_searched_familys_setting_and_refuses_any_other_unknown_name() -> None:
    """RB-993 (5): a searched family's setting is a cell's name; any other unknown name is not."""
    end = START + timedelta(days=400)
    assert cell.searched("ichimoku[9,26,52]") == ("ichimoku", (9, 26, 52))
    assert cell.searched("ema_cross") is None
    for name in ("roc[10]", "ichimoku[9,26,52]", "ema_cross[10,20]"):
        assert Cell(name, AAPL, START, end).strategy == name
    for bad in ("nonsense[10]", "roc", "roc[ten]"):
        with pytest.raises(ValueError, match="called"):
            Cell(bad, AAPL, START, end)


def test_an_hourly_cell_given_daily_bars_is_refused_by_name() -> None:
    hourly = replace(_cell(0, 24), span="1h")
    with pytest.raises(ValueError, match="AAPL on US.*1h"):
        cell.run(hourly, _bars(SHAPE))


def _tree(root: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(text.encode())


def test_the_code_version_is_every_desk_and_lab_module_the_cell_reaches(tmp_path: Path) -> None:
    _tree(
        tmp_path,
        {
            "lab/__init__.py": "",
            "lab/cell.py": "from desk.strategy import decide\nimport json\n",
            "desk/__init__.py": "",
            "desk/strategy.py": "from desk import store\n",
            "desk/store.py": "X = 1\n",
            "desk/broker.py": "Y = 1\n",
        },
    )
    first = cell.code_version(tmp_path)
    assert cell.code_version(tmp_path) == first
    _tree(tmp_path, {"desk/broker.py": "Y = 2\n"})
    assert cell.code_version(tmp_path) == first, "a module the cell never reaches"
    _tree(tmp_path, {"desk/store.py": "X = 2\n"})
    reached = cell.code_version(tmp_path)
    assert reached != first, "a module reached through another"
    (tmp_path / "desk/store.py").write_bytes(b"X = 2\r\n")
    assert cell.code_version(tmp_path) == reached, "the same code checked out on Windows"
    for package in ("lab/__init__.py", "desk/__init__.py"):
        _tree(tmp_path, {package: "Z = 1\n"})
        assert cell.code_version(tmp_path) != reached, f"{package} runs on import"
        reached = cell.code_version(tmp_path)


def test_a_changed_pinned_dependency_changes_the_code_version(tmp_path: Path) -> None:
    _tree(tmp_path, {"lab/__init__.py": "", "lab/cell.py": "", "requirements.txt": "numpy==1.0"})
    before = cell.code_version(tmp_path)
    _tree(tmp_path, {"requirements.txt": "numpy==2.0"})
    assert cell.code_version(tmp_path) != before


def test_another_python_changes_the_code_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _tree(tmp_path, {"lab/__init__.py": "", "lab/cell.py": ""})
    before = cell.code_version(tmp_path)
    monkeypatch.setattr("sys.version", "9.99.0 (another)")
    assert cell.code_version(tmp_path) != before


def test_the_code_version_reaches_the_strategies() -> None:
    reached = cell.reached(cell.ROOT)
    assert {"lab/__init__.py", "lab/cell.py", "desk/strategy.py", "desk/store.py"} <= set(reached)
    assert "lab/grid.py" in reached, "a change to the grid engine is a change to every result"


def test_a_rungs_key_moves_with_all_its_module_reaches_the_cost_model_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    record, rungs = cell.run(_cell(21, 24), _bars(SHAPE)).key, ("lab.rung", "lab.luck")
    judged, old = record.rung("lab.rung"), replace(record, code="older code").rung("lab.rung")
    assert judged == replace(record, code=judged.code) != record
    assert len({judged, record.rung("lab.luck"), judged.rung("lab.luck"), old}) == 4, "a key each"
    assert cell.rungs() == cell.RUNGS and cell.CELL not in cell.RUNGS
    reached = cell.reached(cell.ROOT, "lab.luck")
    _tree(tmp_path, {path: (cell.ROOT / path).read_text("utf-8") for path in reached})
    #: what a change runs again: the trades, the first rung's verdicts, the luck rung's
    touched = {"desk/orders.py": "011", "lab/rung.py": "011", "lab/luck.py": "001"}
    for path, moves in (touched | {"lab/grid.py": "111"}).items():
        before = [cell.code_version(tmp_path), *(cell.rungs(tmp_path)[rung] for rung in rungs)]
        (tmp_path / path).write_bytes((tmp_path / path).read_bytes() + b"Z = 2\n")
        after = [cell.code_version(tmp_path), *(cell.rungs(tmp_path)[rung] for rung in rungs)]
        assert "".join(str(int(a != b)) for a, b in zip(before, after, strict=True)) == moves, path
    #: a key is of the versions the process read as it loaded, whatever the disk says since
    monkeypatch.setattr(cell, "RUNGS", cell.rungs(tmp_path))
    assert record.rung("lab.rung") not in (judged, record.rung("lab.luck"))
    with pytest.raises(ValueError, match=r"lab\.grid is not a rung"):
        record.rung("lab.grid")
    with pytest.raises(ValueError, match=r"lab\.gone: no module"):
        cell.code_version(tmp_path, "lab.gone")


def test_a_rungs_key_ignores_the_modules_that_run_it_and_moves_with_those_that_judge(
    tmp_path: Path,
) -> None:
    ladder = "from lab import cell, cost\ndef go():\n    from lab import pool\n"
    files = {"lab/__init__.py": "", "lab/cell.py": "", "lab/ladder.py": ladder, "lab/cost.py": ""}
    pool = "from lab import ladder, sweep"
    _tree(tmp_path, files | {"lab/pool.py": pool, "lab/sweep.py": ""})
    before = cell.rungs(tmp_path)["lab.ladder"]
    for runner, text in (("lab/pool.py", pool), ("lab/sweep.py", "")):
        _tree(tmp_path, {runner: f"{text}\nZ = 2"})
        assert cell.rungs(tmp_path)["lab.ladder"] == before, runner
    _tree(tmp_path, {"lab/cost.py": "C = 2"})
    assert cell.rungs(tmp_path)["lab.ladder"] != before, "a judge changed"


def test_the_code_version_reads_an_unchanged_file_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-GRID-7: loading took 9.4 minutes as each rung's version parsed the lab again; O352: each
    `ladder.run` read and parsed its 141 files again, 1.6 to 2 s a run. Each file is read once
    while its size and modified time stand; an edited one is read again."""
    files = {"lab/__init__.py": "", "lab/cell.py": "", "lab/cost.py": "C = 1"}
    _tree(tmp_path, files | {"lab/ladder.py": "from lab import cell, cost", "lab/luck.py": ""})
    old = 1_700_000_000_000_000_000  #: older than one tick of the file system's clock
    for path in tmp_path.rglob("*.py"):
        os.utime(path, ns=(old, old))
    read: list[str] = []
    real = Path.read_bytes

    def counting(path: Path) -> bytes:
        read.append(path.name)
        return real(path)

    monkeypatch.setattr(Path, "read_bytes", counting)
    before = cell.rungs(tmp_path)["lab.ladder"]
    assert len(read) == len(set(read)), f"{len(read)} reads of {len(set(read))} files"
    read.clear()
    assert cell.rungs(tmp_path)["lab.ladder"] == before and cell.code_version(tmp_path)
    assert read == [], "an unchanged file read again"
    _tree(tmp_path, {"lab/cost.py": "C = 2"})  #: the same size, a newer time
    assert cell.rungs(tmp_path)["lab.ladder"] != before and set(read) == {"cost.py"}


def test_the_rungs_list_each_folder_once_and_read_each_file_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """grid-rungs-one-walk: every worker loads `rungs()`, which listed each folder again for each
    module asked and stat-ed each file again for each rung. Fresh files (read at every ask) too."""
    ladder = "from lab import cell, cost, luck"
    files = {"lab/__init__.py": "", "lab/cell.py": "from desk import store", "lab/cost.py": ""}
    _tree(tmp_path, files | {"lab/ladder.py": ladder, "lab/luck.py": "from lab import cell, cost"})
    _tree(tmp_path, {"desk/__init__.py": "", "desk/store.py": ""})
    listed: list[str] = []
    read: list[str] = []
    scandir, read_bytes = os.scandir, Path.read_bytes

    def listing(folder: Path) -> Any:
        listed.append(str(folder))
        return scandir(folder)

    def reading(path: Path) -> bytes:
        read.append(str(path))
        return read_bytes(path)

    monkeypatch.setattr(os, "scandir", listing)
    monkeypatch.setattr(Path, "read_bytes", reading)
    versions = cell.rungs(tmp_path)
    assert set(versions) == {"lab.ladder", "lab.luck"}
    assert len(listed) == len(set(listed)), f"{listed}: a folder listed again"
    assert len(read) == len(set(read)), f"{read}: a file read again"
    monkeypatch.undo()
    assert versions["lab.luck"] == cell.code_version(tmp_path, "lab.luck")


def test_an_overnight_rule_is_flat_at_every_close_so_each_buy_is_one_night(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Row 101's control buys every close it may: a trade a night, never one long hold."""
    from dataclasses import replace as swap

    from lab.spec import Holding

    spec = rulebook.specs()["bll_moving_average"]
    bars = _bars([10] * 200 + [11, 12, 13, 14, 5, 5])
    days = [bar.day for bar in bars]
    held = cell.run(_cell(0, 205, "bll_moving_average"), bars).trades
    assert len(held) == 1 and held[0].bought == days[200], "next_open: one long trade"
    night = swap(spec, holding=Holding.OVERNIGHT)
    monkeypatch.setattr(rulebook, "specs", lambda: {"bll_moving_average": night})
    got = cell.run(_cell(0, 205, "bll_moving_average"), bars).trades
    assert got == tuple(Trade(days[n], days[n + 1]) for n in range(200, 204))
    assert cell.run(_cell(0, 203, "bll_moving_average"), bars).trades[-1] == Trade(days[203], None)


def test_a_same_day_rule_in_three_days_running_is_three_trades(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Any holding but next_open is flat at every close: three days wanted in is three trades."""
    from dataclasses import replace as swap

    same_day: Any = object()  #: a holding that is not next_open: RUNGS adds the member
    spec = swap(rulebook.specs()["bll_moving_average"], holding=same_day)
    monkeypatch.setattr(rulebook, "specs", lambda: {"bll_moving_average": spec})
    bars = _bars([10] * 200 + [11, 12, 13, 5, 5])
    days = [bar.day for bar in bars]
    got = cell.run(_cell(0, 204, "bll_moving_average"), bars).trades
    assert got == tuple(Trade(days[n], days[n + 1]) for n in range(200, 203))


def test_a_cells_key_names_its_span() -> None:
    daily, hourly = _cell(0, 24), replace(_cell(0, 24), span="1h")
    assert (daily.span, hourly.span) == ("daily", "1h") and daily != hourly
    assert key(daily, _bars(SHAPE)) != key(hourly, _bars(SHAPE))
    assert key(daily, _bars(SHAPE)).cell.span != key(hourly, _bars(SHAPE)).cell.span
    with pytest.raises(ValueError, match="no span the store holds"):
        replace(daily, span="3h")


def test_a_cells_key_changes_with_the_rates_it_was_priced_with() -> None:
    bars, c = _bars(SHAPE), _cell(0, 24)
    rates = {_day(n): Decimal("0.8") for n in range(25)}
    mended = {**rates, _day(3): Decimal("0.79")}
    assert key(c, bars, rates=rates) == key(c, bars, rates=dict(rates))
    assert key(c, bars, rates=rates) != key(c, bars, rates=mended)
    assert cell.run(c, bars, rates=mended).key == key(c, bars, rates=mended)
    assert key(c, bars, rates=mended).rung("lab.rung").rates == key(c, bars, rates=mended).rates
    pound = replace(c, line=next(one for one in LINES if one.currency == "GBP"))
    assert key(pound, bars, rates=rates) == key(pound, bars, rates=mended)


def test_a_ratio_row_given_no_ratio_is_refused_by_name() -> None:
    mansfield = Cell("mansfield_rs_momentum", AAPL, _day(0), _day(299))
    zweig = replace(mansfield, strategy="zweig_breadth_thrust")
    for one in (mansfield, zweig):
        with pytest.raises(ValueError, match=f"{one.strategy}.*a ratio row reads"):
            cell.run(one, _bars([100] * 300))
    with pytest.raises(ValueError, match="a ratio row reads ratio bars"):
        key(mansfield, _bars([100] * 300))


def test_a_ratio_row_decides_on_its_ratio_and_trades_the_line() -> None:
    flat = _bars([100] * 300)
    last = len(flat) - 1
    steady, falling = _bars([100] * 300), _bars([100] * 297 + [50] * 3)
    mansfield = Cell("mansfield_rs_momentum", AAPL, _day(0), _day(last))
    #: one share, two index lines: two trade lists, and two keys
    quiet, lifted = (cell.run(mansfield, flat, index) for index in (steady, falling))
    assert quiet.trades == () and lifted.trades == (Trade(_day(297), None),)
    assert quiet.key != lifted.key and quiet.key.data != lifted.key.data
    assert key(mansfield, flat, falling) == lifted.key
    #: a variant of a ratio row runs its own settings on the ratio, never the row's published ones
    variant = Cell("mansfield_rs_momentum[entry.n=390,exit.n=260]", AAPL, _day(0), _day(last))
    assert cell.run(variant, flat, falling).trades == ()
    #: Zweig's row reads the breadth counts, never the share's price
    counts = {_day(n): (3, 7) if n < 20 else (9, 1) for n in range(24)}
    zweig = Cell("zweig_breadth_thrust", AAPL, _day(0), _day(23))
    for share in (_bars([100] * 24), _bars(range(100, 124))):
        assert cell.run(zweig, share, spec.ratio_bars(counts)).trades == (Trade(_day(23), None),)
    #: a feed is given to a ratio row only
    with pytest.raises(ValueError, match="a feed is given to a ratio row only"):
        cell.run(_cell(0, 24), _bars(SHAPE), steady)


def test_every_family_the_engine_works_out_on_a_list_of_settings_is_answered_and_ranged() -> None:
    """Each public function of the fast engine taking (p, settings), as `grid.ema_cross` does,
    is a key of `cell.FAMILIES` with a range in `grid_search.WHOLE_RANGES`; each one's first
    listed setting gives one answer under each of his three stops."""
    batch = sorted(
        name
        for name, f in vars(grid).items()
        if inspect.isfunction(f)
        and f.__module__ == grid.__name__
        and not name.startswith("_")
        and list(inspect.signature(f).parameters) == ["p", "settings"]
    )
    assert len(batch) >= 12, f"the engine's list families went missing: {batch}"
    unanswered = [name for name in batch if name not in cell.FAMILIES]
    assert not unanswered, f"families the cell does not answer: {unanswered}"
    unranged = [name for name in batch if name not in grid_search.WHOLE_RANGES]
    assert not unranged, f"families with no range in the search's list: {unranged}"
    bars = _walk(3, 400)
    for name in batch:
        answers = cell.family(name, bars, grid_search.WHOLE_RANGES[name][:1])
        assert len(answers) == 1 and len(answers[0]) == 3, f"{name}: not one answer a stop"


def test_the_five_close_only_families_are_answered_under_his_stops_and_ranged() -> None:
    """RB-956: the five families worked out from closes alone in their own files are answered by
    the cell under each stop exactly as their own buy and stay give, and ranged for the search."""
    import numpy as np

    from lab import (
        grid_bands_revert,
        grid_ema_reclaim,
        grid_rsi_momentum,
        grid_rsi_revert,
        grid_stoch_rsi,
    )
    from lab.presets import STOP_BLOCKS

    own = {
        "rsi_mean_revert": (grid_rsi_revert, (14, 103, 30, 70)),
        "ema_pullback_reclaim": (grid_ema_reclaim, (165, 45, 14, 60)),
        "rsi_momentum_ema": (grid_rsi_momentum, (101, 21, 14, 50, 70)),
        "stoch_rsi_revert": (grid_stoch_rsi, (14, 20, 80)),
        "bbands_mean_revert": (grid_bands_revert, (20, 20, 3, 80)),
    }
    bars = _walk(3, 400)
    p = grid.prices(bars)
    for name, (module, setting) in own.items():
        ranged = grid_search.WHOLE_RANGES.get(name, ())
        assert 0 < len(ranged) <= 100_000, f"{name}: {len(ranged)} settings in its range"
        assert all(len(s) == len(setting) for s in ranged), f"{name}: a setting of the wrong shape"
        enter, stay, unsure = module.family(np.asarray(p.close, dtype=np.float64), [setting])
        answer = cell.family(name, bars, [setting])[0]
        for stop in STOP_BLOCKS:
            if unsure[0].any():
                assert isinstance(answer[stop], str), (name, stop)
                continue
            wanted = grid.trades(grid.overlaid((enter[0], stay[0]), p, stop))
            assert answer[stop] == wanted, (name, stop)


def test_a_family_asked_with_the_adx_filter_buys_only_once_the_trend_is_strong() -> None:
    """Sixty choppy days closing 100 and 101 by turns, then sixty rising by one."""
    closes = [100 + n % 2 for n in range(60)] + [101 + n for n in range(1, 61)]
    start = date(2020, 1, 6)
    bars = tuple(
        Bar(start + timedelta(n), Decimal(c), Decimal(c + 1), Decimal(c - 1), Decimal(c), 1000)
        for n, c in enumerate(closes)
    )
    name = "price_vs_ema_vs_time"
    alone = cell.family(name, bars, [(5,)])[0]
    assert all(not isinstance(d, str) and d[0][0] == 5 for d in alone.values())
    adx = AdxOver(14, 25)
    strong = [adx.see(bar, holding=False) for bar in bars]
    enter = cell.FAMILIES[name](grid.prices(bars), [(5,)])[0][0]
    first = next(n for n in range(len(bars)) if strong[n] and enter[n])
    assert first == 71
    filtered = cell.family(name, bars, [(5,)], adx=(14, 25))
    assert len(filtered) == 1 and set(filtered[0]) == set(STOP_BLOCKS)
    for stop, decided in filtered[0].items():
        assert not isinstance(decided, str), (stop, decided)
        assert decided and decided[0][0] == first, (stop, decided)
        assert all(bought >= first for bought, _ in decided), (stop, decided)
    assert cell.family(name, bars, [(5,)], adx=None) == cell.family(name, bars, [(5,)])
    with pytest.raises(ValueError, match="ADX length"):
        cell.family(name, bars, [(5,)], adx=(0, 25))
