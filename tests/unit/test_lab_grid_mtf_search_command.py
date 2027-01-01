"""One command runs his forty-two hourly pairs over a line of the store (RB-830)."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as store
from desk import venues
from desk.bars import Source
from desk.spans import Timed
from desk.store import Bar
from lab import grid_mtf_search, history_bars, universe

VUSA = next(ln for ln in universe.UNIVERSE if (ln.symbol, ln.venue) == ("VUSA", "LSE"))


def _closes(count: int) -> list[Decimal]:
    """Twenty days up by one from 100, ten down by two, over and over."""
    out = [Decimal(100)]
    while len(out) < count:
        out.append(out[-1] + (1 if len(out) % 30 < 20 else -2))
    return out


def test_one_command_runs_the_forty_two_pairs_on_the_stores_hours_and_keeps_every_try(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    end = history_bars.SEALED_TO
    days = venues.sessions("LSE", end - timedelta(150), end + timedelta(10))
    open_ = [d for d in days if d <= end]
    assert open_ != list(days), "the planted store must reach into the sealed last year"
    closes = _closes(len(days))
    daily = [Bar(d, c, c, c, c, 1000) for d, c in zip(days, closes, strict=True)]
    hours = [
        Timed("1h", datetime.combine(d, time(h), UTC), c, c, c, c, 10)
        for d, c in zip(days, closes, strict=True)
        for h in (10, 11, 12, 13)
    ]
    with store.writing(history_bars.database(tmp_path), Source.ARCHIVE) as opened:
        opened.days(VUSA, daily)
        opened.timed(VUSA, "1h", hours)

    assert grid_mtf_search.main(["VUSA"], {"KESTREL2_DATA": str(tmp_path)}) == 0

    until = len(open_)
    want = grid_mtf_search.search(
        hours[: until * 4], open_, [float(c) for c in closes[:until]]
    )  #: the sealed last year is left out, not refused
    file = tmp_path / "grid_search" / "hourly-pairs-LSE-VUSA.jsonl"
    rows = [json.loads(ln) for ln in file.read_text(encoding="utf-8").splitlines()]
    assert [(tuple(r["pair"]), r["stop"]) for r in rows] == [
        (row.pair, row.stop) for row in want.rows
    ]
    assert [r["gain"] for r in rows] == pytest.approx([row.gain for row in want.rows])
    assert [r["trades"] for r in rows] == [len(row.trades) for row in want.rows]
    assert any(r["trades"] for r in rows), "the planted line no longer trades at all"
    said = capsys.readouterr().out
    assert (
        "126 tries (42 pairs under 3 stops)" in said
        and str(open_[-1]) in said
        and str(file) in said
    ), said
    with pytest.raises(ValueError, match="NOPE"):
        grid_mtf_search.main(["NOPE"], {"KESTREL2_DATA": str(tmp_path)})
    assert date.fromisoformat(str(open_[-1])) <= end
