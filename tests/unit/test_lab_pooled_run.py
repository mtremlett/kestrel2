"""The pooled run: a family's written settings, each under his three stops, scored pooled."""

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import cast

import numpy as np
import pytest
from test_strategy import _walk

from desk.lines import Line
from desk.spans import Timed
from desk.store import Bar
from lab import cell, grid_queue, grid_search, history_bars, pooled_run, pooled_sets, universe
from lab.presets import STOP_BLOCKS, Overlay

START = date(2010, 1, 4)
DAYS, SPLIT_AT, LINES = 1500, 750, 8


def _line(seed: int, drift: float) -> tuple[Bar, ...]:
    """A line of daily bars drifting by `drift` a day with a 1% daily swing, in pence."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable test walk, not a secret
    price, out = 100.0, []
    for n in range(DAYS):
        price *= math.exp(drift + 0.01 * rng.gauss(0.0, 1.0))
        close = Decimal(f"{price:.2f}")
        open_ = Decimal(f"{price * (1 + 0.002 * rng.gauss(0.0, 1.0)):.2f}")
        high = max(close, open_) + Decimal("0.05")
        low = min(close, open_) - Decimal("0.05")
        out.append(Bar(START + timedelta(n), open_, high, low, close, 1000))
    return tuple(out)


def test_a_familys_written_settings_run_pooled_over_every_line_on_the_later_years_with_every_try_told(  # noqa: E501 - the box's named check
) -> None:
    split = START + timedelta(SPLIT_AT)
    tries = len(pooled_sets.chosen("ema_cross")) * len(STOP_BLOCKS)

    rising = {f"UP{i}": _line(i, 0.001) for i in range(LINES)}
    books = pooled_run.books("ema_cross", rising, split)
    assert len(books) == tries
    assert all(rows.shape == (LINES, DAYS - SPLIT_AT) for rows in books.values())
    got = pooled_run.run("ema_cross", rising, split)
    assert got.tries == tries
    assert got.finds, "a trend shared by eight rising lines was not found pooled"

    falling = {f"DN{i}": _line(100 + i, -0.001) for i in range(LINES)}
    assert not pooled_run.run("ema_cross", falling, split).finds

    last = rising["UP3"][-1]
    sealed = {
        **rising,
        "UP3": (*rising["UP3"], replace(last, day=history_bars.SEALED_TO + timedelta(1))),
    }
    with pytest.raises(ValueError, match="UP3"):
        pooled_run.run("ema_cross", sealed, split)
    short = {**rising, "UP5": rising["UP5"][:-10]}
    with pytest.raises(ValueError, match="UP5"):
        pooled_run.run("ema_cross", short, split)


def test_a_pooled_run_scores_each_written_setting_and_stop_over_every_line_as_the_one_line_search_does(  # noqa: E501 - the box's named check
    tmp_path: Path,
) -> None:
    """Over the whole bars, each book's row for a line, keyed as the one-line search keys its
    rows, compounds to the gain that search reports for that setting and stop on that line."""
    lines = {f"W{seed}": _walk(seed, 800) for seed in (3, 4, 5)}
    written = [cast("tuple[int, ...]", s) for s in pooled_sets.chosen("ema_cross")]
    books = pooled_run.books("ema_cross", lines, START)
    per_line = [
        grid_search.search("ema_cross", bars, written, tmp_path / name).rows
        for name, bars in lines.items()
    ]
    called = set.intersection(
        *({f"{r.setting} {r.stop}" for r in rows if not r.refused} for rows in per_line)
    )
    assert called and set(books) == called
    for n, rows in enumerate(per_line):
        for row in (r for r in rows if not r.refused):
            days = books[f"{row.setting} {row.stop}"]
            assert days.shape == (len(lines), 800)
            assert float(np.prod(1 + days[n]) - 1) == pytest.approx(row.gain, rel=1e-9)
    assert pooled_run.run("ema_cross", lines, START).tries == len(written) * len(STOP_BLOCKS)


def test_the_pooled_run_reads_each_lines_prices_leaves_out_an_unlike_line_by_name_and_says_its_answer_in_one_line(  # noqa: E501 - the box's named check
) -> None:
    """`over` reads each line's bars, leaves an unlike line out by name, scores the rest."""
    split = START + timedelta(SPLIT_AT)
    lines = universe.UNIVERSE[:5]
    walks = {line: _line(n, 0.001) for n, line in enumerate(lines)}
    short = lines[4]
    walks[short] = walks[short][:-10]
    told = pooled_run.over("ema_cross", lines, walks.__getitem__, split)
    assert told.startswith("ema_cross: pooled over 4 of 5 lines"), told
    kept = {line.symbol: walks[line] for line in lines[:4]}
    alone = pooled_run.run("ema_cross", kept, split)
    assert f"{alone.tries} tries" in told, told
    assert f"{len(alone.finds)} finds" in told, told
    assert alone.finds, "a trend shared by four rising lines was not found pooled"
    assert "left out" in told and short.symbol in told.split("left out")[1], told

    sealed = dict(walks)
    last = sealed[lines[2]][-1]
    sealed[lines[2]] = (*sealed[lines[2]], replace(last, day=history_bars.SEALED_TO + timedelta(1)))
    with pytest.raises(ValueError, match=lines[2].symbol):
        pooled_run.over("ema_cross", lines, sealed.__getitem__, split)


def test_one_command_runs_a_familys_pooled_search_over_a_lists_held_lines_and_says_its_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command reads a list's held lines, sealed, and prints the pooled search's one line."""
    split = START + timedelta(SPLIT_AT)
    lines = universe.LISTS["funds"][:4]
    walks = {line: _line(n, 0.001) for n, line in enumerate(lines)}
    asked: dict[str, object] = {}

    def held(home: Path, among: Sequence[Line] = universe.UNIVERSE) -> tuple[Line, ...]:
        asked["home"], asked["among"] = home, tuple(among)
        return tuple(lines)

    class Door:
        def __init__(self, path: Path, sealed: bool = False) -> None:
            asked["sealed"], asked["path"] = sealed, path

        def __call__(self, line: Line) -> Sequence[Bar]:
            return walks[line]

    monkeypatch.setattr(history_bars, "lines", held)
    monkeypatch.setattr(history_bars, "Daily", Door)
    code = pooled_run.main(
        ["ema_cross", "funds", split.isoformat()], {"KESTREL2_DATA": str(tmp_path)}
    )
    told = capsys.readouterr().out.strip()
    assert code == 0
    assert told == pooled_run.over("ema_cross", lines, walks.__getitem__, split)
    assert told.startswith("ema_cross: pooled over 4 of 4 lines"), told
    assert asked["home"] == tmp_path
    assert asked["among"] == tuple(universe.LISTS["funds"])
    assert asked["sealed"] is True
    assert asked["path"] == history_bars.database(tmp_path)


def test_one_call_pools_every_written_family_over_the_lines_and_names_each_the_engine_cannot_answer(  # noqa: E501 - the box's named check
) -> None:
    """`every` pools each written family the engine answers, names the rest, totals tries."""
    split = START + timedelta(SPLIT_AT)
    lines = universe.UNIVERSE[:4]
    walks = {line: _line(n, 0.001) for n, line in enumerate(lines)}
    told = pooled_run.every(lines, walks.__getitem__, split, ("ema_cross", "clenow_momentum"))
    rows = told.splitlines()
    assert rows[0] == pooled_run.over("ema_cross", lines, walks.__getitem__, split), told
    assert rows[1].startswith("clenow_momentum: ") and "not answered" in rows[1], told
    tries = pooled_run.tries("ema_cross")
    assert rows[-1] == f"pooled 1 of 2 written families over 4 lines, {tries} tries in all", told
    with pytest.raises(KeyError, match="no_such_family"):
        pooled_run.every(lines, walks.__getitem__, split, ("no_such_family",))


def test_the_pooled_commands_finds_join_the_ladders_waiting_list_once_with_their_tries(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The pooled command puts each find on the ladder's list once, whole; no find, no list."""
    split = START + timedelta(SPLIT_AT)
    lines = universe.LISTS["funds"][:4]
    walks: dict[Line, tuple[Bar, ...]] = {}

    def held(*_: object) -> tuple[Line, ...]:
        return tuple(lines)

    class Door:
        def __init__(self, *_: object, sealed: bool = False) -> None:
            assert sealed

        def __call__(self, line: Line) -> Sequence[Bar]:
            return walks[line]

    monkeypatch.setattr(history_bars, "lines", held)
    monkeypatch.setattr(history_bars, "Daily", Door)
    env = {"KESTREL2_DATA": str(tmp_path)}
    path = tmp_path / grid_queue.WAITING_FILE

    walks.update({line: _line(100 + n, -0.001) for n, line in enumerate(lines)})
    assert pooled_run.main(["ema_cross", "funds", split.isoformat()], env) == 0
    assert not path.exists(), "a pooled run with no find wrote a waiting list"

    env = {"KESTREL2_DATA": str(tmp_path / "rising")}
    (tmp_path / "rising").mkdir()
    path = tmp_path / "rising" / grid_queue.WAITING_FILE
    walks.update({line: _line(n, 0.001) for n, line in enumerate(lines)})
    got = pooled_run.run("ema_cross", {line.symbol: walks[line] for line in lines}, split)
    assert got.finds, "four rising lines gave no pooled find"
    assert pooled_run.main(["ema_cross", "funds", split.isoformat()], env) == 0
    kept = path.read_bytes()
    assert pooled_run.main(["ema_cross", "funds", split.isoformat()], env) == 0
    assert path.read_bytes() == kept, "a find asked again was put on twice"

    waiting = grid_queue.waiting(path)
    assert len(waiting) == len(got.finds)
    written = {tuple(s) for s in pooled_sets.chosen("ema_cross")}
    stops = {stop.value for stop in STOP_BLOCKS}
    for entry in waiting:
        assert entry.family == "ema_cross"
        assert tuple(entry.setting) in written
        assert entry.stop in stops
        assert entry.line == "pooled funds"
        assert entry.timeframe == "daily"
        assert entry.tries == got.tries
    assert sorted(f"{e.setting} {e.stop}" for e in waiting) == sorted(got.finds)


def test_a_familys_later_years_are_read_once_and_a_second_asking_says_the_kept_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """RB-858: a second look at the later years is a second try nobody counts."""
    split = START + timedelta(SPLIT_AT)
    lines = universe.LISTS["funds"][:4]
    walks = {line: _line(n, 0.001) for n, line in enumerate(lines)}
    reads: list[Line] = []

    class Door:
        def __init__(self, *_: object, sealed: bool = False) -> None:
            assert sealed

        def __call__(self, line: Line) -> Sequence[Bar]:
            reads.append(line)
            return walks[line]

    monkeypatch.setattr(history_bars, "lines", lambda *_: tuple(lines))
    monkeypatch.setattr(history_bars, "Daily", Door)
    env = {"KESTREL2_DATA": str(tmp_path)}
    assert pooled_run.main(["ema_cross", "funds", split.isoformat()], env) == 0
    first = capsys.readouterr().out.strip()
    assert reads, "the first asking read no line"
    waiting = (tmp_path / grid_queue.WAITING_FILE).read_bytes()
    for day in (split, split + timedelta(30)):
        reads.clear()
        assert pooled_run.main(["ema_cross", "funds", day.isoformat()], env) == 0
        said = capsys.readouterr().out
        assert not reads, "the later years were read a second time"
        assert first in said and "read before" in said, said
        assert (tmp_path / grid_queue.WAITING_FILE).read_bytes() == waiting


ENGINE_FIRST = {
    "williams_r": (10, 5, 5),
    "keltner_breakout": (5, 15, 15),
    "bb_squeeze_breakout": (10, 25, 15),
    "macd_zero_cross": (5, 20, 103),
    "cci_trend": (20, 50, 5),
    "cci_mean_revert": (20, 100, 50),
    "ema_distance_revert": (5, 5),
    "rsi_mean_revert": (14, 103, 20, 65),
    "rsi_momentum_ema": (45, 5, 14, 45, 65),
}


def test_each_written_setting_reaches_the_engine_in_its_own_order_and_units(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    split = START + timedelta(SPLIT_AT)
    lines = universe.UNIVERSE[:4]
    walks = {line: _line(n, 0.001) for n, line in enumerate(lines)}
    seen: dict[str, tuple[object, ...]] = {}
    engine = cell.family

    def watched(
        name: str, bars: Sequence[Bar], settings: Sequence[tuple[int, ...]]
    ) -> list[dict[Overlay, cell.Decided]]:
        seen.setdefault(name, tuple(settings[0]))
        assert seen[name] == ENGINE_FIRST[name], f"{name} handed {seen[name]}"
        return engine(name, bars, settings)

    monkeypatch.setattr(cell, "family", watched)
    told = pooled_run.every(lines, walks.__getitem__, split, tuple(ENGINE_FIRST)).splitlines()
    for family, row in zip(ENGINE_FIRST, told, strict=False):
        assert row.startswith(f"{family}: pooled over 4 of 4 lines"), row
    assert told[-1].startswith("pooled 9 of 9 written families"), told[-1]
    assert seen == ENGINE_FIRST
    with pytest.raises(ValueError, match="tenths"):
        pooled_run.handed("keltner_breakout", (5, Decimal("2.25")))


def test_the_pooled_command_searches_a_longer_time_frame_and_names_its_finds_for_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Weekly bars with a shared edge: finds are listed as weekly, a line with none is named."""
    lines = tuple(universe.LISTS["funds"][:4])
    start = datetime(2008, 1, 7, tzinfo=UTC)
    shut = history_bars.SEALED_TO + timedelta(1)
    sealed_week = datetime(shut.year, shut.month, shut.day, tzinfo=UTC) - timedelta(shut.weekday())

    def walk(seed: int) -> list[Timed]:
        rng = random.Random(seed)  # noqa: S311 - a repeatable test walk, not a secret
        price, out = 100.0, []
        for n in range(700):
            price *= math.exp(0.002 + 0.01 * rng.gauss(0.0, 1.0))
            close = Decimal(f"{price:.2f}")
            high, low = close + Decimal("0.05"), close - Decimal("0.05")
            out.append(Timed("1wk", start + timedelta(weeks=n), close, high, low, close, 1000))
        return [*out, replace(out[-1], start=sealed_week)]  # a week reaching the sealed year

    walks = {line: walk(100 + n) for n, line in enumerate(lines[:3])}

    def reader(_home: Path, span: str) -> Callable[[Line], Sequence[Timed]]:
        assert span == "1wk"

        def read(line: Line) -> Sequence[Timed]:
            if line not in walks:
                raise history_bars.NeverHeld(f"{line.symbol}: never held")
            return walks[line]

        return read

    monkeypatch.setattr(history_bars, "lines", lambda *_: lines)
    monkeypatch.setattr(history_bars, "reader", reader)
    env = {"KESTREL2_DATA": str(tmp_path)}
    asked = ["ema_cross", "funds", date(2014, 1, 6).isoformat()]
    assert pooled_run.main([*asked, "1wk"], env) == 0
    told = capsys.readouterr().out
    assert "over 3 of 4 lines" in told, told
    assert lines[3].symbol in told.split("no bars of that frame")[1], told
    listed = grid_queue.waiting(tmp_path / grid_queue.WAITING_FILE)
    assert listed and {(e.line, e.timeframe) for e in listed} == {("pooled funds", "1wk")}
    kept = (tmp_path / pooled_run.KEPT_FILE).read_text(encoding="utf-8")
    assert "funds 1wk | ema_cross" in kept, "the weekly reading is not kept apart from the daily"
    with pytest.raises(ValueError, match="30m"):
        pooled_run.main([*asked, "30m"], env)
    with pytest.raises(ValueError, match="no bars on or after"):
        pooled_run.over("ema_cross", lines[:3], reader(tmp_path, "1wk"), date(2030, 1, 7))
