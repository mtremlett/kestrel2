"""The pool's FAULT rows and told lines: each names its own line, never the group's whole list."""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from test_lab_ladder import AAPL, ISF, VUSA, _set

from desk.lines import LINES
from lab import ladder_pool

AT = datetime(2026, 12, 12, 9, tzinfo=UTC)


def test_a_faulted_groups_rows_each_name_only_their_own_line(tmp_path: Path) -> None:
    """EPON, 12 Dec: each row of a 1,965-cell fault repeated the group's whole list of lines. A
    row names its rule, its own line and the idle reason once; the told line names the rule, the
    count and the first few; the second-ask text still says both endings."""
    group = _set(VUSA, ISF, AAPL, *LINES[:5])
    task: ladder_pool.Task = (group, group, ("set", 1, False), [None] * len(group), AT, tmp_path)
    left = [task]
    first = {"breakout_20_10": "no progress for 1800 s, worker idle"}
    hung = ladder_pool.Faulted("no progress for 1800 s, worker idle", frozenset({"breakout_20_10"}))
    (ended,) = ladder_pool._again(left, hung, first)
    tally = Counter[str]()
    with (tmp_path / "rows").open("wb") as out:
        said = ladder_pool._fault(left, ended, AT, out, tally)
    rows = [json.loads(line) for line in (tmp_path / "rows").read_text().splitlines()]
    assert len(rows) == len(group) and not left
    for row, c in zip(rows, group, strict=True):
        assert row["error"] == f"breakout_20_10 on {c.line.symbol}: {ended}"
        assert row["error"].count("no progress for 1800 s") == 2  #: both endings, once each
    (told,) = said
    names = sorted({c.line.symbol for c in group})
    head = f"FAULT: breakout_20_10 on {len(names)} lines ({', '.join(names[:3])}, ...): "
    assert told == head + str(ended) and len(told) < 400
