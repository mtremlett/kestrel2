"""The grind walks his own lines first, then the research list, and carries on where it stopped."""

from pathlib import Path

from test_strategy import _walk

from lab import universe

#: (fast, slow): three settings of the EMA cross, the family searched first.
SETTINGS = ((5, 21), (9, 21), (12, 50))


def test_the_grind_takes_his_lines_first_carries_on_and_says_its_day(tmp_path: Path) -> None:
    """`order(among)` is his held lines in his order, then the list's others, no line twice;
    `run(family, settings, lines, bars_of, folder, most)` searches line after line, at most
    `most` settings this call, carries on where the last call stopped, and says its day."""
    from lab import grind

    among = universe.UNIVERSE[:4]
    order = grind.order(among)
    held = len(universe.WATCHLIST)
    assert order[:held] == universe.WATCHLIST
    assert order[held:] == tuple(ln for ln in among if ln not in universe.WATCHLIST)
    assert len(set(order)) == len(order)
    lines, walk = order[:3], _walk(3, 400)
    first = grind.run("ema_cross", SETTINGS, lines, lambda _: walk, tmp_path, most=4)
    assert first.startswith("ema_cross: 1 of 3 lines done, 4 settings tried, 5 left"), first
    assert "hours left" in first, first
    second = grind.run("ema_cross", SETTINGS, lines, lambda _: walk, tmp_path, most=10)
    assert second.startswith("ema_cross: 3 of 3 lines done, 9 settings tried, 0 left"), second
    assert len(list(tmp_path.iterdir())) == 3, "one file a line"
