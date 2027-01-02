"""Each find goes once to the ladder's waiting list, whole (RB-828)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_strategy import _walk

from desk.spans import Timed
from desk.store import Bar
from lab import cell, grid_judge, grid_queue, grid_search, search_waves, universe
from lab.grid_finds import Found, Kind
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


def _plant(
    folder: Path,
    bars: Sequence[Bar | Timed],
    later_21_earns: bool = True,
    values: Sequence[int] = (17, 19, 21, 24, 27),
    line: str = "VUSA",
) -> None:
    """The grind's kept file for a line: a key line, then a line a setting with its three stops."""
    folder.mkdir(exist_ok=True)
    key = f"{FAMILY} {hashlib.sha256(repr(tuple(bars)).encode()).hexdigest()}"
    lines = [json.dumps(key)]
    for value in values:
        rows = []
        for stop in ("fixed", "support_trail", "atr_ratchet"):
            earns = stop == "fixed" and 19 <= value <= 24
            after = earns and (value != 21 or later_21_earns)
            trades = _trades(earns, after)
            rows.append([[value], stop, trades, 0.0, 0.0, 0.0, None, ""])
        lines.append(json.dumps(rows))
    (folder / f"{FAMILY}-LSE-{line}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_the_grinds_kept_rows_put_their_one_find_on_the_ladders_list_once(tmp_path: Path) -> None:
    """Three neighbours earning before and after the cut under the fixed stop: one find, (21,)."""
    flat = Decimal(100)
    bars = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    vusa = {(each.venue, each.symbol): each for each in universe.UNIVERSE}[("LSE", "VUSA")]

    def bars_of(line: object) -> Sequence[Bar]:
        assert line == vusa
        return bars

    folder, path = tmp_path / "grind", tmp_path / grid_queue.WAITING_FILE
    _plant(folder, bars)
    grid_queue.judge_kept(folder, bars_of, path)
    assert grid_queue.waiting(path) == (
        grid_queue.Entry(FAMILY, (21,), "LSE-VUSA", "daily", "fixed", 15),
    )
    kept = path.read_bytes()
    grid_queue.judge_kept(folder, bars_of, path)
    assert path.read_bytes() == kept
    path.unlink()  # a find already judged comes back to a list that lost it
    grid_queue.judge_kept(folder, bars_of, path)
    assert path.read_bytes() == kept

    other, none = tmp_path / "other", tmp_path / "none.jsonl"
    _plant(other, bars, later_21_earns=False)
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
    _plant(folder, bars)
    odd = folder / f"{FAMILY}-LSE-ISF.jsonl"
    odd.write_text(json.dumps("written for other bars") + "\n", encoding="utf-8")
    env = {"KESTREL2_DATA": str(tmp_path)}
    find = grid_queue.Entry(FAMILY, (21,), "LSE-VUSA", "daily", "fixed", 15)

    assert grid_queue.main([], env) == 1
    said = capsys.readouterr().out
    assert odd.name in said and "1 find" in said
    assert grid_queue.waiting(tmp_path / grid_queue.WAITING_FILE) == (find,)
    assert opened and all(sealed for _, sealed in opened)

    odd.unlink()
    assert grid_queue.main([], env) == 0
    assert "1 find" in capsys.readouterr().out
    assert grid_queue.waiting(tmp_path / grid_queue.WAITING_FILE) == (find,)


def test_a_kept_file_is_judged_on_its_waves_neighbourhood_and_older_settings_spoil_nothing(
    tmp_path: Path,
) -> None:
    """20 is an older look's, not of the wave: counted as a try, never a neighbour. ISF's file
    holds only such settings: refused by name with that reason, and VUSA's after it is judged."""
    flat = Decimal(100)
    bars = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    folder, path = tmp_path / "grind", tmp_path / grid_queue.WAITING_FILE
    _plant(folder, bars, values=(20, 40, 50), line="ISF")
    _plant(folder, bars, values=(17, 19, 20, 21, 24, 27))
    refused = grid_queue.judge_kept(folder, lambda _line: bars, path)
    assert list(refused) == [f"{FAMILY}-LSE-ISF.jsonl"]
    assert "no setting of its neighbourhood" in refused[f"{FAMILY}-LSE-ISF.jsonl"]
    assert grid_queue.waiting(path) == (
        grid_queue.Entry(FAMILY, (21,), "LSE-VUSA", "daily", "fixed", 27),
    )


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
    assert grid_judge.halves(rows, bars) == {
        ("fixed", (30,)): (Answer.PASS, Answer.PASS),
        ("fixed", (10,)): (Answer.FAIL, Answer.FAIL),
        ("fixed", (50,)): (Answer.PASS, Answer.THIN),
    }
    level = _turns(early, ("0.002", "0.002")) + _turns(late, ("0.002", "0.002"))
    assert grid_judge.halves([_row(20, level)], bars) == {}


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
    one find joins the list beside the daily one, named for the hour, and run again adds none."""
    flat = Decimal(100)
    days = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    hours = _hours(1500)
    folder, path = tmp_path / "grind", tmp_path / grid_queue.WAITING_FILE
    _plant(folder, days)
    hourly = tmp_path / "hourly"
    _plant(hourly, hours)
    (hourly / f"{FAMILY}-LSE-VUSA.jsonl").rename(folder / f"{FAMILY}-LSE-VUSA-1h.jsonl")

    refused = grid_queue.judge_kept(
        folder, lambda _line: days, path, frames={"1h": lambda _l: hours}
    )
    assert refused == {}
    assert set(grid_queue.waiting(path)) == {
        grid_queue.Entry(FAMILY, (21,), "LSE-VUSA", "daily", "fixed", 30),
        grid_queue.Entry(FAMILY, (21,), "LSE-VUSA", "1h", "fixed", 30),
    }
    kept = path.read_bytes()
    grid_queue.judge_kept(folder, lambda _line: days, path, frames={"1h": lambda _l: hours})
    assert path.read_bytes() == kept

    none = tmp_path / "none.jsonl"
    assert list(grid_queue.judge_kept(folder, lambda _line: days, none)) == [
        f"{FAMILY}-LSE-VUSA-1h.jsonl"
    ]


def test_a_kept_file_already_judged_and_unchanged_is_not_judged_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-828: the second judging opens no kept rows; a grown file alone is opened again, a
    refused one every time, and all of them after a change of prices, neighbourhood or judge."""
    walk = _walk(3, 400)
    folder, listed = tmp_path / "grind", tmp_path / "list.jsonl"
    folder.mkdir()
    lines = universe.UNIVERSE[:2]
    files = [folder / f"{FAMILY}-{ln.venue}-{ln.symbol}.jsonl" for ln in lines]
    for file in files:
        grid_search.search(FAMILY, walk, ((5,), (6,), (7,)), file)
    assert grid_queue.judge_kept(folder, lambda _: walk, listed) == {}
    before = grid_queue.waiting(listed)
    opened: list[str] = []
    real = Path.open

    def watched(self, *a, **k):  # type: ignore[no-untyped-def]
        if self.parent == folder:
            opened.append(self.name)
        return real(self, *a, **k)

    monkeypatch.setattr(Path, "open", watched)

    def judged(bars: Sequence[Bar] = walk) -> set[str]:
        opened.clear()
        grid_queue.judge_kept(folder, lambda _: bars, listed)
        return set(opened)

    with (tmp_path / "list_judged.jsonl").open("a", encoding="utf-8") as notes:
        notes.write('["torn note, [[')
    assert judged() == set()
    assert grid_queue.waiting(listed) == before
    grid_search.search(FAMILY, walk, ((8,),), files[0])
    assert judged() == {files[0].name}
    both = {file.name for file in files}
    assert judged(_walk(4, 400)) == both  # other prices: judged, and refused, every time
    assert judged(_walk(4, 400)) == both
    assert judged() == set()
    monkeypatch.setitem(search_waves.WAVES[FAMILY], "keep", "rising")
    assert judged() == both
    monkeypatch.setattr(grid_search, "LEG", grid_search.LEG * 2)
    assert judged() == both
    needs = {"desk/orders.py", "lab/cell.py", "lab/grid_search.py", "lab/judge_book.py"}
    needs |= {
        "lab/grid_judge.py",
        "lab/grid_finds.py",
        "lab/grid_queue.py",
        "lab/plateau.py",
        "lab/rung.py",
    }
    assert needs <= set(cell.reached(cell.ROOT, "lab.grid_queue"))
    monkeypatch.setitem(cell.RUNGS, "lab.grid_queue", "a judge changed anywhere it reaches")
    assert judged() == both
    assert judged() == set()


def test_the_kept_results_are_judged_in_the_waves_order_the_first_wave_first(
    tmp_path: Path,
) -> None:
    """Files written for other bars are each refused by name, so the refusals tell the order."""
    folder = tmp_path / "grind"
    folder.mkdir()
    waves = [
        "price_vs_ema_vs_time-LSE-VUSA.jsonl",
        "ema_cross-LSE-ISF.jsonl",
        "ema_cross-LSE-VUSA.jsonl",
        "super_trend-LSE-ISF.jsonl",
        "aaa_no_wave-LSE-ISF.jsonl",
    ]
    for name in waves:
        (folder / name).write_text(json.dumps("other bars") + "\n", encoding="utf-8")
    refused = grid_queue.judge_kept(folder, lambda _line: [], tmp_path / "waiting.jsonl")
    assert list(refused) == waves


def test_hyphen_names_are_judged_whole_and_a_result_for_earlier_prices_is_no_red(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """BRK-B and BT-A by day and BF-A by the hour are judged; a result for earlier prices is passed
    over, said, kept and still counted; a name on no line, a damaged result and, with no bars to
    tell by, the earlier one are refused."""
    flat = Decimal(100)
    days = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    hours = _hours(1500)
    folder, path = tmp_path / "grind", tmp_path / grid_queue.WAITING_FILE
    for name in ("US-BRK-B", "LSE-BT-A", "US-BRK", "US-BF-A-1h", "US-BF-1h"):
        _plant(folder, hours if name.endswith("-1h") else days, line="planted")
        (folder / f"{FAMILY}-LSE-planted.jsonl").rename(folder / f"{FAMILY}-{name}.jsonl")
    _plant(folder, [Bar(d, flat, flat, flat, flat, 999) for d in _days(1500)], line="ISF")
    earlier = folder / f"{FAMILY}-LSE-ISF.jsonl"
    old = earlier.read_bytes()
    damaged = folder / f"{FAMILY}-LSE-VUSA.jsonl"
    damaged.write_text(json.dumps("damaged") + "\n", encoding="utf-8")
    counted = grid_queue.tries(folder)

    refused = grid_queue.judge_kept(folder, lambda _line: days, path, {"1h": lambda _line: hours})

    nameless = [f"{FAMILY}-US-BF-1h.jsonl", f"{FAMILY}-US-BRK.jsonl"]
    assert sorted(refused) == [damaged.name, *nameless]
    assert all("no researched or held line" in refused[name] for name in nameless)
    assert {(e.line, e.timeframe) for e in grid_queue.waiting(path)} == {
        ("US-BRK-B", "daily"),
        ("LSE-BT-A", "daily"),
        ("US-BF-A", "1h"),
    }
    assert earlier.read_bytes() == old and grid_queue.tries(folder) == counted
    assert f"passed over {earlier.name}: written for earlier prices" in capsys.readouterr().out
    assert earlier.name in grid_queue.judge_kept(folder, lambda _line: [], path)


def test_a_share_with_a_hyphen_in_its_name_is_judged_by_its_whole_name(tmp_path: Path) -> None:
    """BF-B and BT-A are each one share; a name no share has is still refused."""
    flat = Decimal(100)
    bars = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    folder, path = tmp_path / "grind", tmp_path / grid_queue.WAITING_FILE
    for name in ("US-BF-B", "LSE-BT-A", "US-BF"):
        _plant(folder, bars, line="planted")
        (folder / f"{FAMILY}-LSE-planted.jsonl").rename(folder / f"{FAMILY}-{name}.jsonl")

    refused = grid_queue.judge_kept(folder, lambda _line: bars, path)

    assert list(refused) == [f"{FAMILY}-US-BF.jsonl"]
    assert sorted(e.line for e in grid_queue.waiting(path)) == ["LSE-BT-A", "US-BF-B"]
