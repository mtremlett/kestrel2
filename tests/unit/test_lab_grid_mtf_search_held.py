"""The hourly pairs command answers for a held line off the research list."""

import json
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as store
from desk import venues
from desk.bars import Source
from desk.lines import Line
from desk.spans import Timed
from desk.store import Bar
from lab import grid_mtf, grid_mtf_search, history_bars, universe
from lab.presets import STOP_BLOCKS


def _planted(tmp_path: Path) -> None:
    """3LGO's made-up hours and days, in the store."""
    held = next(ln for ln in universe.WATCHLIST if ln.symbol == "3LGO")
    assert held not in universe.UNIVERSE
    end = history_bars.SEALED_TO
    days = venues.sessions(held.venue, end - timedelta(150), end)
    closes = [
        Decimal(100 + (n % 30 if n % 30 < 20 else 60 - 2 * (n % 30))) for n in range(len(days))
    ]
    daily = [Bar(d, c, c, c, c, 1000) for d, c in zip(days, closes, strict=True)]
    hours = [
        Timed("1h", datetime.combine(d, time(h), UTC), c, c, c, c, 10)
        for d, c in zip(days, closes, strict=True)
        for h in (10, 11, 12, 13)
    ]
    with store.writing(history_bars.database(tmp_path), Source.ARCHIVE) as opened:
        opened.days(held, daily)
        opened.timed(held, "1h", hours)


def test_a_held_line_off_the_research_list_has_its_hourly_pairs_searched(tmp_path: Path) -> None:
    """Every pair is kept under each of his three stops."""
    _planted(tmp_path)

    assert grid_mtf_search.main(["3LGO"], {"KESTREL2_DATA": str(tmp_path)}) == 0

    file = tmp_path / "grid_search" / "hourly-pairs-LSE-3LGO.jsonl"
    rows = [json.loads(row) for row in file.read_text(encoding="utf-8").splitlines()]
    assert sorted((tuple(row["pair"]), row["stop"]) for row in rows) == sorted(
        (pair, stop.value) for pair in grid_mtf.PAIRS for stop in STOP_BLOCKS
    )


def test_the_pairs_command_answers_for_a_held_line_off_the_research_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Typed with `.L`, it says what it tried; a name that is neither is refused by name."""
    _planted(tmp_path)

    assert grid_mtf_search.main(["3lgo.L"], {"KESTREL2_DATA": str(tmp_path)}) == 0

    assert "126 tries (42 pairs under 3 stops)" in capsys.readouterr().out
    with pytest.raises(ValueError, match="NOPE"):
        grid_mtf_search.main(["NOPE"], {"KESTREL2_DATA": str(tmp_path)})


def test_the_hourly_pairs_are_asked_of_a_held_line_off_the_research_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Found, it is refused only for want of bars; `.L` asks London, a bare name New York first."""
    asked: list[Line] = []

    def no_hours(_: Path, line: Line, *__: object) -> list[Timed]:
        asked.append(line)
        return []

    monkeypatch.setattr(store, "timed", no_hours)
    monkeypatch.setattr(history_bars.Daily, "traded", lambda *_: [])
    env = {"KESTREL2_DATA": str(tmp_path)}
    for typed in ("SMGB", "iii.L", "III"):  # SMGB: off the list; III: on both markets
        with pytest.raises(ValueError, match="before the sealed year"):
            grid_mtf_search.main([typed], env)
    assert [f"{ln.venue}:{ln.symbol}" for ln in asked] == ["LSE:SMGB", "LSE:III", "US:III"]
    with pytest.raises(ValueError, match="NOSUCHNAME"):
        grid_mtf_search.main(["NOSUCHNAME"], env)
