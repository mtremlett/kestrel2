"""Where the grid's cells are kept: the lines a store holds, and one pass at a time on a folder."""

from __future__ import annotations

import os
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as database
from desk import strategy, venues
from desk.bars import Source
from desk.lines import STAMP_DUTY, Line
from desk.store import Bar
from lab import cell, sweep, universe

DAY = date(2026, 11, 13)
START = DAY - timedelta(200)
BOEING, BAE = Line("BA", "US", "USD", 1), Line("BA", "LSE", "GBP", 1, STAMP_DUTY)


def _keep(root: Path, line: Line, lift: int = 0, split: int = 0, path: Path | None = None) -> None:
    """A line's file listed in the store folder at root (`held` lists it), and its bars but
    the last in the history database beside it (or at path): a slow wave, so rules trade on it,
    its first `split` bars at ten times the price, as before a split nobody adjusted."""
    days = venues.sessions(line.venue, START, DAY - timedelta(1))
    up = [n % 40 if n % 80 < 40 else 40 - n % 40 for n in range(len(days))]
    wave = [Decimal(100 + lift + step) * (10 if n < split else 1) for n, step in enumerate(up)]
    bars = [Bar(d, p, p + 1, p - 1, p, 9) for d, p in zip(days, wave, strict=True)]
    (root / line.venue).mkdir(parents=True, exist_ok=True)
    (root / line.venue / f"{line.symbol}.csv").touch()
    with database.writing(path or root.parent / database.LIVE, Source.ARCHIVE) as opened:
        opened.daily(line, bars[:-1])


def test_a_pass_refused_for_a_held_folder_names_the_pid_that_holds_it(tmp_path: Path) -> None:
    held = rf"held by pid {os.getpid()} since 20\d\d-"
    with sweep.alone(tmp_path), pytest.raises(RuntimeError, match=held):
        sweep.alone(tmp_path)
    (tmp_path / sweep.HOLDER).unlink()
    with sweep.alone(tmp_path / "other"):
        (tmp_path / "other" / sweep.HOLDER).unlink()
        with pytest.raises(RuntimeError, match="holder unknown"):
            sweep.alone(tmp_path / "other")


def test_held_is_every_ticker_the_store_has_bars_for_the_list_or_not(tmp_path: Path) -> None:
    other = Line("ZZZZ", "LSE", "GBP", 1, STAMP_DUTY)
    root = tmp_path / "store"
    for line in (BOEING, BAE, other):
        _keep(root, line)
    (root / "US" / "BA.faults.csv").touch()  # a line's faults note is never a ticker
    assert sweep.held(root) == (BAE, other, BOEING)
    assert sweep.held(root)[0] is next(x for x in universe.UNIVERSE if x == BAE)


def test_a_variants_held_positions_are_the_desks_decisions_at_its_settings(
    tmp_path: Path,
) -> None:
    _keep(tmp_path / "store", BOEING)
    bars = universe.read(tmp_path / database.LIVE, BOEING).bars
    name = "bollinger_pullback[width=1.5]"
    said = strategy.decide({BOEING.symbol: bars}, {"bollinger_pullback": {"width": Decimal("1.5")}})
    held: list[bool] = []
    for d in (d for d in said if d.strategy == "bollinger_pullback"):
        was = held[-1] if held else False
        held.append({strategy.Action.BUY: True, strategy.Action.SELL: False}.get(d.action, was))
    assert any(held) and cell._held(cell.Cell(name, BOEING, START, DAY), bars) == held


def test_each_program_the_sweep_and_worlds_tests_run_has_a_time_limit() -> None:
    """A program that never ends is ended and named, so it cannot hang a share (RB-1081)."""
    import ast

    bare = []
    for file in ("test_lab_sweep.py", "test_lab_worlds.py"):
        source = Path(__file__).with_name(file).read_text(encoding="utf-8")
        for call in (n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)):
            limited = "timeout" in {word.arg for word in call.keywords}
            if ast.unparse(call.func) == "subprocess.run" and not limited:
                bare.append(f"{file}: {ast.unparse(call.args[0])[:60]}")
    assert not bare, f"programs started with no time limit: {bare}"


def test_the_old_ladders_variant_maker_is_gone_and_nothing_names_it() -> None:
    """The old ladder's variant maker (lab/chain) is deleted, and nothing still names it."""
    root = Path(__file__).resolve().parents[2]
    assert not (root / "lab" / "chain.py").exists()
    assert not (root / "tests" / "unit" / ("test_lab" + "_chain.py")).exists()
    marks = ("test_lab" + "_chain", "lab/" + "chain.py", "lab." + "chain")
    files = [*(root / "lab").rglob("*.py"), *(root / "tests").rglob("*.py")]
    files += [*(root / "manifest").glob("*.toml"), root / "manifest.toml"]
    named = sorted(
        f.relative_to(root).as_posix()
        for f in files
        if any(m in f.read_text(encoding="utf-8") for m in marks)
    )
    assert named == [], f"still named in {named}"
