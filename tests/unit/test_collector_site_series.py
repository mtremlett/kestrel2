"""The evening collection keeps the free series the saved strategy pages lack."""

import json
from datetime import UTC, datetime
from pathlib import Path

from desk import collector

WANTED = (
    "IRLTLT01JPM156N IR3TIB01MXM156N IRSTCI01BRM156N DEXBZUS DEXMXUS RBUSBIS RBAUBIS RBBRBIS"
    " RBCABIS RBCHBIS RBXMBIS RBGBBIS RBMXBIS RBJPBIS CSCICP03USM665S PCOPPUSDM"
).split()


def _fred(_: str) -> bytes:
    row = {"date": "2026-11-01", "realtime_start": "2026-12-01", "value": "4.10"}
    return json.dumps({"observations": [row]}).encode()


def test_the_series_the_saved_strategy_pages_lack_are_kept(tmp_path: Path) -> None:
    now = datetime(2026, 12, 8, 22, 15, tzinfo=UTC)
    assert collector.run(tmp_path, {"FRED_API_KEY": "hidden"}, now, _fred) == 0
    assert [s for s in WANTED if not collector.macro(tmp_path, s, now)] == []
