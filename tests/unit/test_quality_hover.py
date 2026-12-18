"""The hover reads a venue's round that kept no line as unknown, never fresh."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, quality
from desk.lines import LINES
from desk.store import Bar

SPY = next(line for line in LINES if line.symbol == "SPY")
TODAY = date(2026, 11, 17)
NOW = datetime.combine(TODAY, time(), UTC)
DAYS = [date(2026, 11, d) for d in (9, 10, 11, 12, 13, 16)]


def seeded(path: Path, planted: set[date]) -> Path:
    with bars.writing(path / bars.LIVE, bars.Source.IBKR) as held:
        held.days(
            SPY, [Bar(d, *(Decimal(600 + d.day),) * 4, 1000) for d in DAYS if d not in planted]
        )
    return path / bars.LIVE


def test_a_round_that_kept_no_line_makes_the_hover_unknown(tmp_path: Path) -> None:
    path = seeded(tmp_path, set())
    farm = "HMDS data farm connection is broken:ushmds"
    ask = [
        (
            NOW - timedelta(minutes=m),
            f"London: five-minute round: {k} of 13 lines kept, 0 of "
            f"them with faults listed, {13 - k} refused by the broker ({farm}); late",
        )
        for m, k in ((15, 13), (10, 0), (5, 0), (0, 0))
    ]
    folder = tmp_path / "receipts"
    folder.mkdir()
    rows = [
        json.dumps({"at": at.isoformat(), "done": [said], "missed": [], "pad": "x" * 40000})
        for at, said in ask
    ]
    other = "New: five-minute round: 9 of 9 lines kept, 0 of them with faults listed, 0 refused"
    rows.append(json.dumps({"at": NOW.isoformat(), "done": [other], "missed": []}))
    (folder / f"{TODAY}.jsonl").write_text("".join(f"{r}\n" for r in rows), "utf-8")
    empty = quality.emptied(tmp_path, NOW)
    assert empty is not None and empty[0] == NOW - timedelta(minutes=10)  # since the first empty
    said, ok = quality.hover({"live": path}, [SPY], NOW, emptied=empty)
    assert not ok and "fresh" not in said
    assert said == (
        f"data quality UNKNOWN: London round kept no line since {empty[0].isoformat()}: {farm}"
    )
    (folder / f"{TODAY}.jsonl").write_text(f"{rows[0]}\n", "utf-8")
    assert quality.emptied(tmp_path, NOW) is None  # a round that kept its lines
    assert quality.hover({"live": path}, [SPY], NOW, emptied=None) == quality.hover(
        {"live": path}, [SPY], NOW
    )
