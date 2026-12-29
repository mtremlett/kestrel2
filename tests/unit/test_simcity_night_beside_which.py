"""A red SimCity night names the night it rose beside, and what changed between the two."""

from __future__ import annotations

import json
from dataclasses import fields
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, cast

from desk import simcity_night
from desk.broker import RANDOM_FAULTS
from desk.store import Bar

FIRST = datetime(2026, 12, 27, 23, 0, tzinfo=UTC)
SECOND = FIRST.replace(day=28)
APART, SEEDS = "book not the broker's, CRASH", "range(0, 40)"
BARS = {"VUAG": [Bar(date(2026, 12, 22), *(Decimal(50),) * 4, 1)]}
MOVED = {"VUAG": [Bar(date(2026, 12, 22), *(Decimal(51),) * 4, 1)]}


def _live(root: Path, at: datetime, count: int, bars: dict[str, list[Bar]]) -> simcity_night.Night:
    """A night of 40 worlds, its one row seen on so many days of world 1, ended and kept."""
    blank: dict[str, Any] = {f.name: () for f in fields(simcity_night.Night)}
    blank |= {"census": {}, "weeks": {}, "met": dict.fromkeys((None, *RANDOM_FAULTS), 0)}
    blank |= {"worlds": 40, "days": 1, "deaths": 0, "withheld": 0, "trips": 0, "at": at}
    rows = {APART: simcity_night.Finding(count, 1, {1: count})}
    night = simcity_night.Night(**cast("Any", blank | {"rows": rows}))
    nights = simcity_night.past(root)
    return simcity_night.ended(root, at, nights, night, SEEDS, "as now", bars)


def test_a_red_night_names_the_night_it_rose_beside_and_whether_the_desk_or_prices_changed(
    tmp_path: Path,
) -> None:
    same, other, moved, old = (tmp_path / name for name in ("same", "other", "moved", "old"))
    for root in (same, other, moved, old):
        assert _live(root, FIRST, 2, BARS).green, "a first night has none to rise beside"

    red = _live(same, SECOND, 9, BARS)
    assert not red.green, "a row that rose from 2 days to 9 is still red"
    assert f"beside the night of {FIRST.isoformat()}" in red.words(), red.words()
    assert "desk code the same, prices the same" in red.words(), red.words()

    kept = json.loads((other / simcity_night.FINDINGS).read_text("utf-8"))
    kept[-1]["desk"] = "another desk's mark"
    (other / simcity_night.FINDINGS).write_text(json.dumps(kept), encoding="utf-8")
    red = _live(other, SECOND, 9, BARS)
    assert not red.green and "desk code changed since, prices the same" in red.words(), red.words()

    red = _live(moved, SECOND, 9, MOVED)
    assert not red.green and "desk code the same, prices changed since" in red.words(), red.words()

    kept = json.loads((old / simcity_night.FINDINGS).read_text("utf-8"))
    del kept[-1]["desk"], kept[-1]["bars"]  #: a night kept before either mark
    (old / simcity_night.FINDINGS).write_text(json.dumps(kept), encoding="utf-8")
    words = _live(old, SECOND, 9, BARS).words()
    assert "desk code not kept that night, prices not kept that night" in words, words
