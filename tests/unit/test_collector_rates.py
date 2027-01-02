"""The evening collection asks for Britain's overnight rate and the US curve's missing points."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from desk import bars, collector

WANTED = ("IUDSOIA", "DGS6MO", "DGS20", "DGS30")


def _fred(_: str) -> bytes:
    return json.dumps({"observations": [{"date": "2026-12-07", "value": "4.10"}]}).encode()


def test_the_uk_overnight_rate_and_the_us_curve_points_are_kept(tmp_path: Path) -> None:
    now = datetime(2026, 12, 8, 22, 15, tzinfo=UTC)
    assert collector.run(tmp_path, {"FRED_API_KEY": "hidden"}, now, _fred) == 0
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as one:
        rows = one.execute("SELECT DISTINCT subject FROM fact WHERE source = 'fred'").fetchall()
    assert set(WANTED) <= {row[0] for row in rows}
