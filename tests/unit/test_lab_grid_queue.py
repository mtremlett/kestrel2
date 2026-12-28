"""Each find goes once to the ladder's waiting list, whole (RB-828)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from itertools import product
from pathlib import Path

import pytest

from desk.lines import Line
from desk.spans import Timed
from desk.store import Bar
from lab import grid_queue, grid_search, universe
from lab.grid_finds import Found, Kind
from lab.plateau import Grid, Setting
from lab.rung import Answer

FAMILY = "price_vs_ema_vs_time"
WHERE = {"family": "ema_cross", "line": "SPY", "timeframe": "daily", "stop": "trail"}


def test_a_find_is_written_once_with_all_its_parts_and_a_lead_or_refusal_is_refused(
    tmp_path: Path,
) -> None:
    """Two finds, one put twice, read back as two whole entries; a lead and a refusal refused."""
    path = tmp_path / "waiting.jsonl"
    assert grid_queue.waiting(path) == ()
    first = Found(Kind.FIND, (5, 25), "(5, 25) 2 deep and earns on later years")
    second = Found(Kind.FIND, (20, Decimal("0.5")), "(20, 0.5) 2 deep and earns on later years")
    grid_queue.add(path, first, tries=77224, **WHERE)
    other = {"family": "kell_breakout", "line": "VUSA", "timeframe": "1h", "stop": "atr"}
    grid_queue.add(path, second, tries=27, **other)
    grid_queue.add(path, first, tries=77224, **WHERE)
    kept = path.read_bytes()
    for bad in (Found(Kind.LEAD, (5, 25), "a lead"), Found(Kind.REFUSED, None, "no plateau")):
        with pytest.raises(ValueError, match=bad.kind.value):
            grid_queue.add(path, bad, tries=9, **WHERE)
    assert path.read_bytes() == kept
    assert grid_queue.waiting(path) == (
        grid_queue.Entry("ema_cross", (5, 25), "SPY", "daily", "trail", 77224),
        grid_queue.Entry("kell_breakout", (20, Decimal("0.5")), "VUSA", "1h", "atr", 27),
    )


def test_each_find_joins_the_ladders_list_once_with_its_rule_line_bars_stop_and_tries(
    tmp_path: Path,
) -> None:
    """A find with no tries is refused and leaves no file; one with tries is kept whole."""
    path = tmp_path / "waiting.jsonl"
    find = Found(Kind.FIND, (30, 30), "(30, 30) 2 deep and earns on later years")
    with pytest.raises(ValueError, match="tries"):
        grid_queue.add(path, find, tries=0, **WHERE)
    assert not path.exists()
    grid_queue.add(path, find, tries=1, **WHERE)
    assert grid_queue.waiting(path) == (
        grid_queue.Entry("ema_cross", (30, 30), "SPY", "daily", "trail", 1),
    )


def _days(n: int) -> list[date]:
    """n weekdays ending on the last Friday of October 2025, before the seal."""
    out: list[date] = []
    day = date(2025, 10, 31)
    while len(out) < n:
        if day.weekday() < 5:
            out.append(day)
        day -= timedelta(days=1)
    return out[::-1]


def _trades(earn_before: bool, earn_after: bool) -> list[tuple[int, int, str, str]]:
    """40 trades sold before bar 1,000 and 40 bought after it, 2 and 4 per cent by turns."""
    made = []
    for half, earn in ((range(5, 805, 20), earn_before), (range(1005, 1485, 12), earn_after)):
        for k, bought in enumerate(half):
            up = ("102", "104")[k % 2]
            made.append((bought, bought + 6, "100", up if earn else str(200 - int(up))))
    return made


def _plant(folder: Path, bars: Sequence[Bar | Timed], later_30_earns: bool) -> None:
    """The grind's kept file for VUSA: a key line, then a line a setting holding its three stops."""
    folder.mkdir(exist_ok=True)
    key = f"{FAMILY} {hashlib.sha256(repr(tuple(bars)).encode()).hexdigest()}"
    lines = [json.dumps(key)]
    for value in (24, 27, 30, 33, 37):
        rows = []
        for stop in ("fixed", "support_trail", "atr_ratchet"):
            earns = stop == "fixed" and value in (27, 30, 33)
            after = earns and (value != 30 or later_30_earns)
            trades = _trades(earns, after)
            rows.append([[value], stop, trades, 0.0, 0.0, 0.0, None, ""])
        lines.append(json.dumps(rows))
    (folder / f"{FAMILY}-LSE-VUSA.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_the_grinds_kept_rows_put_their_one_find_on_the_ladders_list_once(tmp_path: Path) -> None:
    """Three neighbours earning before and after the cut under the fixed stop: one find, (30,)."""
    flat = Decimal(100)
    bars = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    vusa = {(each.venue, each.symbol): each for each in universe.UNIVERSE}[("LSE", "VUSA")]

    def bars_of(line: object) -> Sequence[Bar]:
        assert line == vusa
        return bars

    folder, path = tmp_path / "grind", tmp_path / grid_queue.WAITING_FILE
    _plant(folder, bars, later_30_earns=True)
    grid_queue.judge_kept(folder, bars_of, path)
    assert grid_queue.waiting(path) == (
        grid_queue.Entry(FAMILY, (30,), "LSE-VUSA", "daily", "fixed", 15),
    )
    kept = path.read_bytes()
    grid_queue.judge_kept(folder, bars_of, path)
    assert path.read_bytes() == kept

    other, none = tmp_path / "other", tmp_path / "apart" / "none.jsonl"
    none.parent.mkdir()
    _plant(other, bars, later_30_earns=False)
    grid_queue.judge_kept(other, bars_of, none)
    assert grid_queue.waiting(none) == ()


def test_one_command_judges_the_grinds_folder_and_a_file_it_cannot_judge_stops_no_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """ISF's kept file was written for other bars: it is named and left, VUSA's find still joins
    the list, and the command ends red; with that file gone it ends green and adds nothing."""
    flat = Decimal(100)
    bars = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    opened: list[tuple[Path, bool]] = []

    def door(path: Path, sealed: bool = False) -> object:
        opened.append((path, sealed))
        return lambda _line: bars

    monkeypatch.setattr("lab.history_bars.Daily", door)
    folder = tmp_path / "grind"
    _plant(folder, bars, later_30_earns=True)
    odd = folder / f"{FAMILY}-LSE-ISF.jsonl"
    odd.write_text(json.dumps("written for other bars") + "\n", encoding="utf-8")
    env = {"KESTREL2_DATA": str(tmp_path)}
    find = grid_queue.Entry(FAMILY, (30,), "LSE-VUSA", "daily", "fixed", 15)

    assert grid_queue.main([], env) == 1
    said = capsys.readouterr().out
    assert odd.name in said and "1 find" in said
    assert grid_queue.waiting(tmp_path / grid_queue.WAITING_FILE) == (find,)
    assert opened and all(sealed for _, sealed in opened)

    odd.unlink()
    assert grid_queue.main([], env) == 0
    assert "1 find" in capsys.readouterr().out
    assert grid_queue.waiting(tmp_path / grid_queue.WAITING_FILE) == (find,)


def _flat(count: int) -> list[Bar]:
    """`count` flat made-up days: only their number and order matter to the split."""
    one = Decimal(100)
    return [
        Bar(date(2015, 1, 1) + timedelta(days=n), one, one, one, one, 1000) for n in range(count)
    ]


def _turns(bought: range, gains: tuple[str, str]) -> list[grid_search.Trade]:
    """A trade bought at each bar, sold five bars on, its gains taken by turns."""
    return [
        (at, at + 5, Decimal(100), Decimal(100) * (1 + Decimal(gains[n % 2])))
        for n, at in enumerate(bought)
    ]


def _row(setting: int, trades: list[grid_search.Trade]) -> grid_search.Row:
    """A kept row under the fixed stop; its summary figures play no part in the split."""
    return grid_search.Row((setting,), "fixed", tuple(trades), 0.0, 0.0, 0.0, None)


def test_each_kept_setting_is_answered_on_the_picking_years_and_the_later_years_after_costs() -> (
    None
):
    """RB-993 (2): bought and sold before the two-thirds cut picks, bought after it is later; a
    trade across the cut or still open counts in neither; each gain pays both legs."""
    bars = _flat(1500)
    early, late = range(0, 800, 20), range(1010, 1490, 12)
    across = [(995, 1005, Decimal(100), Decimal(50)), (1494, None, Decimal(100), None)]
    winner = _turns(early, ("0.02", "0.04")) + _turns(late, ("0.02", "0.04")) + across
    loser = _turns(early, ("-0.02", "-0.04")) + _turns(late, ("-0.02", "-0.04"))
    thin = _turns(early, ("0.02", "0.04")) + _turns(range(1010, 1130, 12), ("0.02", "0.04"))
    unworked = grid_search.Row((40,), "fixed", (), None, None, None, None, "floating point")
    rows = [_row(30, winner), _row(10, loser), _row(50, thin), unworked]
    assert grid_queue.halves(rows, bars) == {
        ("fixed", (30,)): (Answer.PASS, Answer.PASS),
        ("fixed", (10,)): (Answer.FAIL, Answer.FAIL),
        ("fixed", (50,)): (Answer.PASS, Answer.THIN),
    }
    level = _turns(early, ("0.002", "0.002")) + _turns(late, ("0.002", "0.002"))
    assert grid_queue.halves([_row(20, level)], bars) == {}


def _hours(n: int) -> list[Timed]:
    """n flat made-up hourly bars, eight a weekday from 13:00 UTC, ending before the seal."""
    out: list[Timed] = []
    one = Decimal(100)
    for day in _days(n // 8 + 1):
        for hour in range(13, 21):
            start = datetime(day.year, day.month, day.day, hour, tzinfo=UTC)
            out.append(Timed("1h", start, one, one, one, one, 1000))
    return out[-n:]


def test_the_grinds_hourly_kept_file_is_judged_on_the_lines_hours_and_joins_the_list_as_hourly(
    tmp_path: Path,
) -> None:
    """A line's hourly kept file is judged on its hourly bars, never passed over unsaid: its
    one find joins the list beside the daily one, named for the hour, each picked from the tries of
    both files, and run again adds none."""
    flat = Decimal(100)
    days = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    hours = _hours(1500)
    folder, path = tmp_path / "grind", tmp_path / grid_queue.WAITING_FILE
    _plant(folder, days, later_30_earns=True)
    hourly = tmp_path / "hourly"
    _plant(hourly, hours, later_30_earns=True)
    (hourly / f"{FAMILY}-LSE-VUSA.jsonl").rename(folder / f"{FAMILY}-LSE-VUSA-1h.jsonl")

    refused = grid_queue.judge_kept(
        folder, lambda _line: days, path, frames_of={"1h": lambda _l: hours}
    )
    assert refused == ({}, {"find": 2})
    assert set(grid_queue.waiting(path)) == {
        grid_queue.Entry(FAMILY, (30,), "LSE-VUSA", "daily", "fixed", 30),
        grid_queue.Entry(FAMILY, (30,), "LSE-VUSA", "1h", "fixed", 30),
    }
    kept = path.read_bytes()
    grid_queue.judge_kept(folder, lambda _line: days, path, frames_of={"1h": lambda _l: hours})
    assert path.read_bytes() == kept

    apart = tmp_path / "apart"
    apart.mkdir()
    alone, _ = grid_queue.judge_kept(folder, lambda _line: days, apart / "none.jsonl")
    assert list(alone) == [f"{FAMILY}-LSE-VUSA-1h.jsonl"]


def _file(folder: Path, name: str, bars: Sequence[Bar], values: Mapping[Setting, bool]) -> Path:
    """A kept file by this name: each setting under the fixed stop, earning in both parts or not."""
    folder.mkdir(exist_ok=True)
    family = name.partition("-")[0]
    key = f"{family} {hashlib.sha256(repr(tuple(bars)).encode()).hexdigest()}"
    rows = [
        [[value, "fixed", _trades(earns, earns), 0.0, 0.0, 0.0, None, ""]]
        for value, earns in values.items()
    ]
    file = folder / f"{name}.jsonl"
    file.write_text("\n".join(map(json.dumps, [key, *rows])) + "\n", encoding="utf-8")
    return file


def test_a_lucky_setting_or_a_few_far_apart_make_no_find_however_they_earn(tmp_path: Path) -> None:
    """The spaced look's three averages, 5, 103 and 201 days, all earn: they are no neighbours, so
    no bar is read for them. One lucky average among five neighbours is refused too."""
    bars, path = _flat(1500), tmp_path / "waiting.jsonl"
    folder = tmp_path / "grind"
    _file(
        folder, f"{FAMILY}-US-GLD", bars, dict[Setting, bool].fromkeys(((5,), (103,), (201,)), True)
    )

    def none(_line: object) -> Sequence[Bar]:
        raise AssertionError("a bar was read for a file no plateau can stand in")

    assert grid_queue.judge_kept(folder, none, path) == ({}, {grid_queue.CANNOT_STAND: 1})
    alone: dict[Setting, bool] = {(value,): value == 30 for value in (24, 27, 30, 33, 37)}
    _file(folder, f"{FAMILY}-US-SPY", bars, alone)
    said = grid_queue.judge_kept(folder, lambda _line: bars, path)
    assert said == ({}, {grid_queue.CANNOT_STAND: 1, "refused": 1})
    assert grid_queue.waiting(path) == ()


def test_a_stopped_run_carries_on_and_a_file_is_judged_again_only_when_it_has_grown(
    tmp_path: Path,
) -> None:
    """Stopped at its second line, the next run reads that line alone, a line of its record cut
    short or not; a third run reads none; a
    file that grew is read again, and every find, its own file grown or not, is still one entry, now
    under the whole search's larger count and so by a new name; a smaller count never lowers it, and
    a pooled find keeps the count of its own search."""
    bars, path, folder = _flat(1500), tmp_path / "waiting.jsonl", tmp_path / "grind"
    earns: dict[Setting, bool] = dict.fromkeys(((24,), (27,), (30,), (33,), (37,)), True)
    for name in ("GLD", "SPY"):
        _file(folder, f"{FAMILY}-US-{name}", bars, earns)
    read: list[str] = []

    def door(line: Line, stops: bool = False) -> Sequence[Bar]:
        read.append(line.symbol)
        if stops and line.symbol == "SPY":
            raise KeyboardInterrupt
        return bars

    with pytest.raises(KeyboardInterrupt):
        grid_queue.judge_kept(folder, lambda line: door(line, stops=True), path)
    (judged,) = tmp_path.glob("*.tsv")
    with judged.open("a", encoding="utf-8") as torn:
        torn.write(f"\n{FAMILY}-US-SPY.jsonl\t12")
    grid_queue.judge_kept(folder, door, path)
    grid_queue.judge_kept(folder, door, path)
    assert read == ["GLD", "SPY", "SPY"]
    was = grid_queue.waiting(path)
    assert [(entry.line, entry.tries) for entry in was] == [("US-GLD", 10), ("US-SPY", 10)]
    pooled = {"family": FAMILY, "line": "funds", "timeframe": "daily", "stop": "fixed"}
    grid_queue.add(path, Found(Kind.FIND, (30,), "pooled"), tries=3, **pooled)
    _file(folder, f"{FAMILY}-US-SPY", bars, {(21,): False, **earns})
    grid_queue.judge_kept(folder, door, path)
    gld, spy, funds = grid_queue.waiting(path)
    assert read[3:] == ["SPY"] and funds.tries == 3
    assert (gld, spy) == tuple(replace(entry, tries=11) for entry in was)
    assert gld.name != was[0].name and spy.name != was[1].name
    kept, again = path.read_bytes(), Found(Kind.FIND, spy.setting, "picked again")
    where = {"family": FAMILY, "line": spy.line, "timeframe": "daily", "stop": spy.stop}
    grid_queue.add(path, again, tries=10, **where)
    assert path.read_bytes() == kept


def test_a_find_of_every_family_the_search_walks_joins_the_list_and_no_other_familys(
    tmp_path: Path,
) -> None:
    """Every family's own ranges can show a plateau, so each gives its planted find under its own
    name, a dash in the line's name and all, and a family nobody walks is refused by name."""
    bars, path, folder = _flat(1500), tmp_path / "waiting.jsonl", tmp_path / "grind"
    for family, tried in grid_search.WHOLE_RANGES.items():
        whole = set(tried)
        grid = grid_queue.declared(family)
        at = next((s for s in product(*grid) if _block(grid, s) <= whole and _block(grid, s)), None)
        assert at is not None, family
        _file(folder, f"{family}-US-BRK-B", bars, dict.fromkeys(_block(grid, at), True))
    _file(folder, "made_up-US-BRK-B", bars, {(30,): True})
    refused, _ = grid_queue.judge_kept(folder, lambda _line: bars, path)
    assert list(refused) == ["made_up-US-BRK-B.jsonl"] and "no family" in str(refused)
    found = [(entry.family, entry.line) for entry in grid_queue.waiting(path)]
    assert found == [(f, "US-BRK-B") for f in sorted(grid_search.WHOLE_RANGES) if f in str(found)]
    assert len(found) == len(list(folder.glob("*.jsonl"))) - 1
    own = next(ln for ln in universe.WATCHLIST if ln not in universe.UNIVERSE)
    _file(folder, f"{FAMILY}-{own.venue}-{own.symbol}", bars, {(30,): True})
    assert len(grid_queue.judge_kept(folder, lambda _line: bars, path)[0]) == 1  #: his own is known


def _block(grid: Grid, setting: Setting) -> set[Setting]:
    """A setting and its every neighbour on the grid; none where it stands on an edge."""
    ranks = [values.index(value) for values, value in zip(grid, setting, strict=True)]
    if any(n in (0, len(values) - 1) for n, values in zip(ranks, grid, strict=True)):
        return set()
    return set(product(*(values[n - 1 : n + 2] for n, values in zip(ranks, grid, strict=True))))


def test_a_torn_or_empty_kept_file_is_named_and_every_other_files_find_still_joins(
    tmp_path: Path,
) -> None:
    """One file cut short in its last line and one with nothing in it: both refused by name, the
    whole file's find put on with the tries that are whole; none of it ends the run."""
    bars, path, folder = _flat(1500), tmp_path / "waiting.jsonl", tmp_path / "grind"
    earns: dict[Setting, bool] = dict.fromkeys(((24,), (27,), (30,), (33,), (37,)), True)
    for name in ("GLD", "SPY"):
        _file(folder, f"{FAMILY}-US-{name}", bars, earns)
    with (folder / f"{FAMILY}-US-GLD.jsonl").open("a", encoding="utf-8") as torn:
        torn.write('[[[41], "fix')
    (folder / f"{FAMILY}-US-AAPL.jsonl").write_text("", encoding="utf-8")
    refused, _ = grid_queue.judge_kept(folder, lambda _line: bars, path)
    assert sorted(refused) == [f"{FAMILY}-US-AAPL.jsonl", f"{FAMILY}-US-GLD.jsonl"]
    assert [(e.line, e.tries) for e in grid_queue.waiting(path)] == [("US-SPY", 10)]


def test_a_whole_line_of_another_shape_in_any_record_stops_no_other_file(tmp_path: Path) -> None:
    """A row that is a number in one kept file, a note that is a list and a said size that is a
    word: the file is refused by name, and the other's find still joins with the tries counted."""
    bars, path, folder = _flat(1500), tmp_path / "waiting.jsonl", tmp_path / "grind"
    earns: dict[Setting, bool] = dict.fromkeys(((24,), (27,), (30,), (33,), (37,)), True)
    for name in ("GLD", "SPY"):
        _file(folder, f"{FAMILY}-US-{name}", bars, earns)
    with (folder / f"{FAMILY}-US-GLD.jsonl").open("a", encoding="utf-8") as odd:
        odd.write("7\n")
    (folder / f"{FAMILY}-US-GLD.note").write_text("[1]", encoding="utf-8")
    (folder / f"{FAMILY}-US-SPY.note").write_text('{"all": 7}', encoding="utf-8")
    judged = tmp_path / grid_queue.JUDGED_FILE.format(grid_queue._code())
    judged.write_text(f"{FAMILY}-US-SPY.jsonl\tsize\tfind\t.\n", encoding="utf-8")
    refused, _ = grid_queue.judge_kept(folder, lambda _line: bars, path)
    assert list(refused) == [f"{FAMILY}-US-GLD.jsonl"]
    assert [(e.line, e.tries) for e in grid_queue.waiting(path)] == [("US-SPY", 10)]


def test_a_torn_line_of_the_list_is_named_and_neither_it_nor_the_next_find_is_in_the_way(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The finds before and after a line cut short are read whole, and the line is said."""
    path = tmp_path / "waiting.jsonl"
    find = Found(Kind.FIND, (30,), "(30,) 2 deep and earns on later years")
    grid_queue.add(path, find, tries=9, **WHERE)
    with path.open("a", encoding="utf-8") as torn:
        torn.write('\n["ema_cross", [5, 2')
    grid_queue.add(path, find, tries=9, **{**WHERE, "line": "GLD"})
    capsys.readouterr()
    assert [entry.line for entry in grid_queue.waiting(path)] == ["SPY", "GLD"]
    said = capsys.readouterr()
    assert "waiting.jsonl line 3, cut short" in said.err and not said.out
