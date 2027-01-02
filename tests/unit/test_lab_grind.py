"""The grind walks his own lines first, then the research list, and carries on where it stopped."""

import json
import sqlite3
from pathlib import Path

import pytest
from test_strategy import _walk

from desk.lines import REFERENCE
from lab import universe

#: (fast, slow): three settings of the EMA cross, the family searched first.
SETTINGS = ((5, 21), (9, 21), (12, 50))


def test_the_grind_takes_his_lines_first_carries_on_and_says_its_day(tmp_path: Path) -> None:
    """`order(among)` is his held lines in his order, then the list's others, no line twice;
    `run(family, settings, lines, bars_of, folder, most)` searches line after line, at most
    `most` settings this call, carries on where the last call stopped, and says its day."""
    from lab import grid_search, grind

    among = universe.UNIVERSE[:4]
    order = grind.order(among)
    held = len(universe.WATCHLIST)
    assert order[:held] == universe.WATCHLIST
    assert order[held:] == tuple(ln for ln in among if ln not in universe.WATCHLIST)
    assert len(set(order)) == len(order)
    lines, walk = order[:3], _walk(3, 400)
    older = tmp_path / f"ema_cross-{lines[0].venue}-{lines[0].symbol}.jsonl"
    grid_search.search("ema_cross", walk, ((20, 100),), older)  # held, not asked
    first = grind.run("ema_cross", SETTINGS, lines, lambda _: walk, tmp_path, most=4)
    assert first.startswith("ema_cross: 1 of 3 lines done, 4 settings tried, 5 left"), first
    assert "hours left" in first, first
    second = grind.run("ema_cross", SETTINGS, lines, lambda _: walk, tmp_path, most=10)
    assert second.startswith("ema_cross: 3 of 3 lines done, 9 settings tried, 0 left"), second
    assert len(list(tmp_path.glob("*.jsonl"))) == 3, "one file a line"


def test_the_grind_writes_each_searched_lines_page_of_its_best_three(tmp_path: Path) -> None:
    """RB-912: after the grind searches a line, that line's page of its best three settings by
    yearly return after costs sits beside its kept rows, read from them, never run again."""
    from lab import grid_search, grind, ticker_page

    lines, walk = grind.order(universe.UNIVERSE[:4])[:3], _walk(3, 400)
    grind.run("ema_cross", SETTINGS, lines, lambda _: walk, tmp_path, most=4)
    for line, searched in zip(lines, (True, True, False), strict=True):
        name = f"ema_cross-{line.venue}-{line.symbol}"
        page = tmp_path / f"{name}.txt"
        assert page.is_file() is searched, (line.symbol, searched)
        if searched:
            found = grid_search.search("ema_cross", walk, (), tmp_path / f"{name}.jsonl", 0)
            words = ticker_page.page("ema_cross", line.symbol, ticker_page.best(found, walk, 3))
            assert page.read_text(encoding="utf-8").rstrip("\n") == words
    assert len(list(tmp_path.glob("*.jsonl"))) == 2, "one file of kept rows a searched line"


def test_the_grind_passes_over_a_line_with_no_prices_by_name_and_walks_on(tmp_path: Path) -> None:
    """RB-946 (1): a line with no bar before the seal is passed over by name; the walk goes on."""
    from lab import grind

    lines, walk = grind.order(universe.UNIVERSE[:4])[:3], _walk(3, 400)
    empty = lines[1]
    said = grind.run(
        "ema_cross", SETTINGS[:2], lines, lambda ln: () if ln == empty else walk, tmp_path, 10
    )
    assert said.startswith("ema_cross: 2 of 3 lines done, 4 settings tried, 0 left"), said
    assert f"passed over {empty.symbol}: no prices before the seal" in said, said
    kept = {p.name for p in tmp_path.glob("*.jsonl")}
    assert kept == {f"ema_cross-{ln.venue}-{ln.symbol}.jsonl" for ln in (lines[0], lines[2])}


def test_the_grind_walks_every_family_given_one_after_another(tmp_path: Path) -> None:
    """RB-946 (2): several families are walked in turn, each over every line, one day line each."""
    from lab import grind

    lines, walk = grind.order(universe.UNIVERSE[:4])[:2], _walk(3, 400)
    ranges = {"ema_cross": ((5, 21), (9, 21)), "roc": ((10, 0), (20, 0))}
    said = grind.walk(ranges, lines, lambda _: walk, tmp_path, 100).splitlines()
    assert len(said) == 3, said
    assert said[0].startswith("ema_cross: 2 of 2 lines done, 4 settings tried"), said
    assert said[1].startswith("roc: 2 of 2 lines done, 4 settings tried"), said
    assert len(list(tmp_path.glob("*.jsonl"))) == 4
    short = tmp_path / "short"
    short.mkdir()
    said = grind.walk(ranges, lines, lambda _: walk, short, 3).splitlines()
    assert said[0].startswith("ema_cross: 1 of 2 lines done, 3 settings tried"), said
    assert said[1].startswith("roc: 0 of 2 lines done, 0 settings tried"), said
    assert not list(short.glob("roc-*.jsonl"))


def test_every_line_gets_its_wide_pass_before_any_line_gets_a_close_one(tmp_path: Path) -> None:
    """RB-962 (1): `walk(..., wide=n)` first tries n settings of each family spread from the first
    to the last of its range on every line, before any line gets another; a short call leaves no
    line past its wide share, and a later call goes on to the rest. The day says the wide pass."""
    from lab import grid_search, grind

    lines, walk = grind.order(universe.UNIVERSE[:4])[:3], _walk(3, 400)
    ranges = {
        "ema_cross": ((5, 21), (9, 21), (12, 50), (20, 100)),
        "roc": ((10, 0), (20, 0), (30, 0), (40, 0)),
    }

    def held(folder: Path, family: str, line: object) -> set[tuple[int, ...]]:
        file = folder / f"{family}-{line.venue}-{line.symbol}.jsonl"  # type: ignore[attr-defined]
        if not file.is_file():
            return set()
        return {row.setting for row in grid_search.search(family, walk, (), file, 0).rows}

    said = grind.walk(ranges, lines, lambda _: walk, tmp_path, 12, wide=2)
    for family, settings in ranges.items():
        for line in lines:
            assert held(tmp_path, family, line) == {settings[0], settings[-1]}, (family, line)
    assert "wide pass: 2 families, 3 of 3 lines" in said, said
    short = tmp_path / "short"
    short.mkdir()
    grind.walk(ranges, lines, lambda _: walk, short, 5, wide=2)
    assert all(len(held(short, f, ln)) <= 2 for f in ranges for ln in lines)
    grind.walk(ranges, lines, lambda _: walk, tmp_path, 100, wide=2)
    for family, settings in ranges.items():
        for line in lines:
            file = tmp_path / f"{family}-{line.venue}-{line.symbol}.jsonl"
            rows = grid_search.search(family, walk, (), file, 0).rows
            close = set(grind.close(settings, 2, rows))
            assert held(tmp_path, family, line) == {settings[0], settings[-1]} | close


def test_the_close_look_tries_only_between_two_neighbouring_spaced_settings_that_both_earned() -> (
    None
):
    """RB-962 (2): `grind.close(settings, count, rows)` is the closer look after a spaced one of
    `count` settings: only the settings between two neighbouring spaced settings that both earned
    a yearly return above nothing after costs under at least one stop; never the spaced ones."""
    from lab import grid_search, grind

    settings = tuple((n,) for n in range(2, 12))
    spaced = ((2,), (5,), (8,), (11,))

    def rows(earned: set[tuple[int, ...]]) -> list[grid_search.Row]:
        out = []
        for s in spaced:
            out.append(grid_search.Row(s, "fixed", (), None, -0.02, None, None))
            yearly = 0.05 if s in earned else None
            out.append(grid_search.Row(s, "trail", (), None, yearly, None, None))
        return out

    assert tuple(grind.close(settings, 4, rows({(2,), (5,), (11,)}))) == ((3,), (4,))
    assert tuple(grind.close(settings, 4, rows({(11,)}))) == ()
    assert tuple(grind.close(settings, 4, rows({(2,), (8,)}))) == ()
    every = tuple(s for s in settings if s not in spaced)
    assert tuple(grind.close(settings, 4, rows(set(spaced)))) == every


def test_a_line_given_only_its_spaced_look_is_sampled_never_done(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-962 (4): a line holding only some of a family's range is sampled, never done."""
    from lab import grind

    monkeypatch.setattr(grind, "close", lambda *_: ())
    lines, walk = grind.order(universe.UNIVERSE[:4])[:3], _walk(3, 400)
    ranges = {
        "ema_cross": ((5, 21), (9, 21), (12, 50), (20, 100)),
        "roc": ((10, 0), (20, 0), (30, 0), (40, 0)),
    }
    said = grind.walk(ranges, lines, lambda _: walk, tmp_path, 100, wide=2).splitlines()
    for family in ranges:
        (day,) = [s for s in said if s.startswith(f"{family}: ")]
        assert day.startswith(f"{family}: 0 of 3 lines done"), day
        assert "3 lines sampled, never called full" in day, day


def test_the_grind_tells_every_try_counted_across_lines_and_families(tmp_path: Path) -> None:
    """RB-827: every setting under every stop on every line and family is one try, told and
    given back for the luck rung, whatever this call itself tried."""
    from lab import grind

    lines, walk = grind.order(universe.UNIVERSE[:4])[:3], _walk(3, 400)
    ranges = {
        "ema_cross": ((5, 21), (9, 21), (12, 50), (20, 100)),
        "roc": ((10, 0), (20, 0), (30, 0), (40, 0)),
    }
    said = grind.walk(ranges, lines, lambda _: walk, tmp_path, 100).splitlines()
    assert said[-1].startswith("tries counted: 72"), said
    assert grind.tries(tmp_path) == 72
    again = grind.walk(ranges, lines, lambda _: walk, tmp_path, 100).splitlines()
    assert again[-1].startswith("tries counted: 72"), again


def test_a_line_with_nothing_left_is_known_without_opening_its_kept_rows(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A finished line's note gives its day and tries; other bars set its file aside."""
    from lab import grind

    lines, walk = grind.order(universe.UNIVERSE[:4])[:2], _walk(3, 400)
    ranges = {"ema_cross": SETTINGS[:2]}
    grind.walk(ranges, lines, lambda _: walk, tmp_path, 100)
    opened: list[str] = []
    real = Path.open

    def watched(self: Path, *args: object, **kwargs: object) -> object:
        if self.suffix == ".jsonl":
            opened.append(self.name)
        return real(self, *args, **kwargs)  # type: ignore[call-overload]

    monkeypatch.setattr(Path, "open", watched)
    said = grind.walk(ranges, lines, lambda _: walk, tmp_path, 100).splitlines()
    assert opened == [], f"kept rows opened again: {opened}"
    assert said[0].startswith("ema_cross: 2 of 2 lines done, 4 settings tried, 0 left"), said
    assert said[-1].startswith("tries counted: 12"), said
    other = _walk(4, 400)
    grind.walk(ranges, lines, lambda ln: other if ln == lines[1] else walk, tmp_path, 100)
    assert [f.name.split(".")[0] for f in (tmp_path / "stale").glob("*.jsonl")], "not set aside"


def test_a_ticker_the_store_holds_nothing_for_is_named_and_the_grind_walks_on(
    tmp_path: Path,
) -> None:
    """RB-1069: a ticker with no daily bars in the store, between two sound ones, is named as
    unread and both others are answered; it takes none of the call's settings. A store that is
    not there, or cannot be read, still stops the grind."""
    from desk import bars
    from lab import grind, history_bars

    sound, empty, other = [ln for ln in universe.UNIVERSE[:8] if ln not in REFERENCE][:3]
    with bars.writing(tmp_path / bars.LIVE) as opened:
        for line in (sound, other):
            opened.days(line, _walk(3, 400))
    daily = history_bars.Daily(history_bars.database(tmp_path), sealed=False)
    kept = tmp_path / "grind"
    kept.mkdir()
    said = grind.run("ema_cross", SETTINGS[:2], (sound, empty, other), daily, kept, most=4)
    assert said.startswith("ema_cross: 2 of 3 lines done, 4 settings tried, 0 left"), said
    assert f"passed over {empty.symbol}: the store holds no daily bars" in said, said
    named = {p.name for p in kept.glob("*.jsonl")}
    assert named == {f"ema_cross-{ln.venue}-{ln.symbol}.jsonl" for ln in (sound, other)}

    gone = history_bars.Daily(history_bars.database(tmp_path / "gone"), sealed=False)
    with pytest.raises(FileNotFoundError):
        grind.run("ema_cross", SETTINGS, (sound,), gone, kept, most=4)
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / bars.HISTORY).write_text("no database " * 100, encoding="utf-8")
    torn = history_bars.Daily(history_bars.database(broken), sealed=False)
    with pytest.raises(sqlite3.DatabaseError):
        grind.run("ema_cross", SETTINGS, (sound,), torn, kept, most=4)


def test_every_line_gets_its_wide_look_on_its_hours_too_before_any_close_look(
    tmp_path: Path,
) -> None:
    """RB-962 (1), the time frames: `walk(..., wide=n, hours=...)` gives every line on its days
    and on its hours n spaced settings before any closer look; hours kept in a file named with
    the hour; the day names the time frames; every try is counted."""
    from test_lab_grid_search import _hours

    from lab import grid_search, grind
    from lab.presets import STOP_BLOCKS

    lines, days, hours = grind.order(universe.UNIVERSE[:4])[:2], _walk(3, 400), _hours()
    settings = ((5, 21), (9, 21), (12, 50), (20, 100))
    said = grind.walk(
        {"ema_cross": settings},
        lines,
        lambda _: days,
        tmp_path,
        8,
        wide=2,
        frames_of={"1h": lambda _: hours},
    )
    for line in lines:
        for suffix, bars in (("", days), ("-1h", hours)):
            file = tmp_path / f"ema_cross-{line.venue}-{line.symbol}{suffix}.jsonl"
            assert file.is_file(), file.name
            held = {r.setting for r in grid_search.search("ema_cross", bars, (), file, 0).rows}
            assert held == {settings[0], settings[-1]}, (file.name, held)
    assert len(list(tmp_path.glob("*.jsonl"))) == 4
    assert "2 time frames" in said and "2 of 2 lines" in said, said
    assert grind.tries(tmp_path) == 8 * len(STOP_BLOCKS)


def test_the_grind_command_walks_his_four_hour_bars_beside_the_day_and_the_hour(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Part of RB-829: the grind command searches each of his time frames the store holds bars
    of, beyond the day and the hour, each in its own file named with its frame; a frame the store
    holds none of for the line (the two-hour, the week) is passed over, the walk going on."""
    from test_lab_grid_search import _hours

    from desk import bars
    from desk.spans import Timed
    from lab import grind

    line = next(ln for ln in universe.UNIVERSE if ln not in REFERENCE)
    monkeypatch.setattr(universe, "WATCHLIST", (line,))
    monkeypatch.setattr(universe, "UNIVERSE", (line,))
    hours = _hours()
    fours = tuple(
        Timed("4h", b.start.replace(hour=12), b.open, b.high, b.low, b.close, b.volume)
        for b in hours[::7]
    )
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.days(line, _walk(3, 400))
        opened.timed(line, "1h", hours)
        opened.timed(line, "4h", fours)
    assert grind.main(["900", "ema_cross"], {"KESTREL2_DATA": str(tmp_path)}) == 0
    kept = {p.name for p in (tmp_path / "grind").glob("*.jsonl")}
    stem = f"ema_cross-{line.venue}-{line.symbol}"
    assert {f"{stem}.jsonl", f"{stem}-1h.jsonl", f"{stem}-4h.jsonl"} <= kept, kept


def test_the_grind_day_line_counts_its_finds_among_the_lines_it_searched(tmp_path: Path) -> None:
    """Part of RB-829: the day line counts the lines on which some setting under one
    of his stops earned above nothing a year after costs, counted from the kept rows."""
    from lab import grid_search, grind

    lines = grind.order(universe.UNIVERSE[:4])[:3]
    walks = {ln: _walk(3 + n, 400) for n, ln in enumerate(lines)}
    said = grind.run("ema_cross", SETTINGS, lines, lambda ln: walks[ln], tmp_path, most=9)
    found = 0
    for line in lines:
        file = tmp_path / f"ema_cross-{line.venue}-{line.symbol}.jsonl"
        rows = grid_search.search("ema_cross", walks[line], (), file, 0).rows
        found += any(r.yearly is not None and r.yearly > 0 for r in rows)
    words = f"{found} lines with a setting earning above nothing after costs"
    assert found > 0 and words in said, said
    again = grind.run("ema_cross", SETTINGS, lines, lambda ln: walks[ln], tmp_path, most=9)
    assert words in again, again
    for note in tmp_path.glob("*.note"):  # notes written before finds were kept
        old = json.loads(note.read_text(encoding="utf-8"))
        note.write_text(json.dumps({k: v[:5] for k, v in old.items()}), encoding="utf-8")
    old_said = grind.run("ema_cross", SETTINGS, lines, lambda ln: walks[ln], tmp_path, most=9)
    assert words in old_said, old_said


def test_the_grind_command_drops_below_normal_priority_before_it_searches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Part of RB-829: the grind yields to trading, the deep runs and the sweep. Its command puts
    its own process below normal priority through the known-answer check's one way of doing so,
    once, before any line's kept file is written; the line is searched after."""
    from desk import bars
    from lab import grind, known_answers

    line = next(ln for ln in universe.UNIVERSE if ln not in REFERENCE)
    monkeypatch.setattr(universe, "WATCHLIST", (line,))
    monkeypatch.setattr(universe, "UNIVERSE", (line,))
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.days(line, _walk(3, 400))
    kept_when_quietened: list[list[Path]] = []
    folder = tmp_path / "grind"
    monkeypatch.setattr(
        known_answers,
        "quiet",
        lambda: kept_when_quietened.append(sorted(folder.glob("*.jsonl"))),
    )
    assert grind.main(["40", "ema_cross"], {"KESTREL2_DATA": str(tmp_path)}) == 0
    assert kept_when_quietened == [[]], kept_when_quietened
    assert (folder / f"ema_cross-{line.venue}-{line.symbol}.jsonl").is_file()


def test_a_short_call_gives_the_first_line_its_wide_look_in_every_family_before_the_second(
    tmp_path: Path,
) -> None:
    """RB-824: the spaced look goes line by line across every family, so a call's share is not
    spent on one family's every line while the families behind it get none."""
    from lab import grind

    lines, walk = grind.order(universe.UNIVERSE[:4])[:2], _walk(3, 400)
    ranges = {
        "ema_cross": ((5, 21), (20, 100)),
        "roc": ((10, 0), (40, 0)),
        "obv": ((5,), (50,)),
    }
    grind.walk(ranges, lines, lambda _: walk, tmp_path, 3, wide=1)
    first, second = lines
    for family in ranges:
        assert (tmp_path / f"{family}-{first.venue}-{first.symbol}.jsonl").is_file(), family
        assert not (tmp_path / f"{family}-{second.venue}-{second.symbol}.jsonl").is_file(), family


def test_the_grind_walks_each_waves_whole_neighbourhood_in_the_waves_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-1114: each wave whole on every line, in the waves' order, with no three-setting spread."""
    from lab import card_london, grind, history_bars, search_waves

    asked: list[tuple[tuple[object, ...], set[str]]] = []

    def walk(*args: object, **named: object) -> str:
        asked.append((args, set(named)))
        return "walked"

    monkeypatch.setattr(grind, "walk", walk)
    monkeypatch.setattr(card_london, "keep", lambda _: None)
    for name in ("database", "Daily", "reader"):
        monkeypatch.setattr(history_bars, name, lambda *_a, **_k: None)
    assert grind.main(["500"], {"KESTREL2_DATA": str(tmp_path)}) == 0
    ((args, named),) = asked
    waves = [(f, search_waves.settings(f)) for f in search_waves.GRIDS]
    assert isinstance(args[0], dict) and list(args[0].items()) == waves
    assert (len(args), named) == (
        5,
        {"frames_of", "seconds"},
    ), "lines, bars, folder, most; no spread"


def test_the_grind_command_ends_its_stretch_in_five_minutes_and_the_next_carries_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """RB-829: no further line is opened after five minutes; the next call carries on."""
    import time

    from lab import grid_search, grind, history_bars, known_answers

    lines, walk = grind.order(universe.UNIVERSE[:4])[:4], _walk(3, 400)
    clock, searched = [0.0], []
    real = grid_search.search

    def slow(family, bars, settings, file, room=None):  # type: ignore[no-untyped-def]
        if settings and room:
            clock[0] += 200.0
            searched.append(file.name)
        return real(family, bars, settings, file, room)

    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(grid_search, "search", slow)
    monkeypatch.setattr(known_answers, "quiet", lambda: None)
    monkeypatch.setattr(grind, "order", lambda _: lines)
    monkeypatch.setattr(history_bars, "database", lambda home: home)
    monkeypatch.setattr(history_bars, "Daily", lambda *_, **__: lambda _: walk)
    monkeypatch.setattr("lab.grid_queue.main", lambda *_: 0)  # these lines are not judged
    argv, env = ["1000", "price_vs_ema_vs_time"], {"KESTREL2_DATA": str(tmp_path)}
    assert grind.main(argv, env) == 0
    first = capsys.readouterr().out
    assert len(searched) == 2, searched
    assert "price_vs_ema_vs_time: 2 of 4 lines done" in first, first
    assert "stopped after 5 minutes" in first, first
    assert grind.main(argv, env) == 0
    second = capsys.readouterr().out
    assert len(searched) == len(set(searched)) == 4, searched
    assert "price_vs_ema_vs_time: 4 of 4 lines done" in second, second
    ranges, fresh = {"ema_cross": SETTINGS}, tmp_path / "late"
    fresh.mkdir()  # a call already out of time still tries one new line, never none
    said = grind.walk(ranges, lines, lambda _: walk, fresh, 100, seconds=0)
    assert said.startswith("ema_cross: 1 of 4 lines done"), said


def test_a_file_of_changed_prices_is_set_aside_and_searched_again(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """29 Dec 2026: one line's mended prices halted the whole search. Its file is kept in `stale`,
    said in a line, its tries still counted, and the line is searched again."""
    from lab import grid_search, grind

    lines = grind.order(universe.UNIVERSE[:4])[:1]
    old, new = _walk(3, 400), _walk(4, 400)
    name = f"ema_cross-{lines[0].venue}-{lines[0].symbol}.jsonl"
    grind.run("ema_cross", SETTINGS, lines, lambda _: old, tmp_path, most=10)
    was, tried = (tmp_path / name).read_bytes(), grind.tries(tmp_path)
    capsys.readouterr()
    said = grind.run("ema_cross", SETTINGS, lines, lambda _: new, tmp_path, most=10)
    assert said.startswith("ema_cross: 1 of 1 lines done, 3 settings tried, 0 left"), said
    assert f"{name}: its prices have changed; kept in stale" in capsys.readouterr().out
    (kept,) = (tmp_path / "stale").glob("*.jsonl")
    assert kept.read_bytes() == was
    assert grind.tries(tmp_path) == 2 * tried
    assert grid_search.search("ema_cross", new, (), tmp_path / name, 0).tried == tried
