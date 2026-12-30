"""The settings sweep answers for a held line off the research list."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as store
from desk import venues
from desk.bars import Source
from desk.lines import Line
from desk.store import Bar
from lab import grid_adx_search, grid_combo_search, grid_search, history_bars, universe


class Asked(Exception):
    """A command got as far as asking for a line's prices."""


def test_the_sweep_answers_for_a_held_line_off_the_research_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """3LGO's made-up days: two settings are swept and kept under that line; no list, no sweep."""
    held = next(ln for ln in universe.WATCHLIST if ln.symbol == "3LGO")
    assert held not in universe.UNIVERSE
    end = history_bars.SEALED_TO
    days = venues.sessions(held.venue, end - timedelta(600), end)
    closes = [Decimal(100 + min(n % 40, 40 - n % 40)) for n in range(len(days))]
    daily = [Bar(d, c, c, c, c, 1000) for d, c in zip(days, closes, strict=True)]
    with store.writing(history_bars.database(tmp_path), Source.ARCHIVE) as opened:
        opened.days(held, daily)
    few = grid_search.WHOLE_RANGES["ema_cross"][:2]
    monkeypatch.setitem(grid_search.WHOLE_RANGES, "ema_cross", few)
    env = {"KESTREL2_DATA": str(tmp_path)}

    assert grid_search.main(["ema_cross", "3lgo.l"], env) == 0
    kept = tmp_path / "grid_search" / f"ema_cross-{held.venue}-3LGO.jsonl"
    assert kept.read_text("utf-8").strip()
    with pytest.raises(ValueError, match="NOSUCH"):
        grid_search.main(["ema_cross", "NOSUCH"], env)


def test_each_line_search_asks_for_the_prices_of_a_held_line_off_the_research_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """3LGO is held and not researched; NOPE is on no list."""
    held = next(ln for ln in universe.WATCHLIST if ln.symbol == "3LGO")
    assert held not in universe.UNIVERSE

    def asked(line: Line) -> None:
        raise Asked(line.symbol)

    monkeypatch.setattr(history_bars, "Daily", lambda *_, **__: asked)
    monkeypatch.setattr(grid_adx_search, "frame_bars", lambda _home, line, *_: asked(line))
    env = {"KESTREL2_DATA": str(tmp_path)}
    commands: tuple[tuple[Callable[..., int], list[str]], ...] = (
        (grid_search.main, ["ema_cross"]),
        (grid_adx_search.main, ["ema_cross"]),
        (grid_combo_search.main, []),
    )
    for main, before in commands:
        with pytest.raises(Asked, match="3LGO"):
            main([*before, "3LGO"], env)
        with pytest.raises(ValueError, match="NOPE"):
            main([*before, "NOPE"], env)
