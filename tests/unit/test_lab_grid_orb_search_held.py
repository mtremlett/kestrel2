"""The opening-range search runs on a held line off the research list."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as store
from desk.spans import Timed
from lab import grid_orb_search, universe

HELD = next(ln for ln in universe.WATCHLIST if ln.symbol == "3LGO")


def test_a_held_line_off_the_research_list_has_its_opening_ranges_searched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert HELD not in universe.UNIVERSE
    price = Decimal(100)
    start = datetime(2024, 12, 2, 8, tzinfo=UTC)
    bars = [
        Timed("15m", start + timedelta(minutes=15 * at), price, price + 1, price - 1, price, 1000)
        for at in range(8)
    ]
    monkeypatch.setattr(store, "timed", lambda *_: bars)
    env = {"KESTREL2_DATA": str(tmp_path)}

    assert grid_orb_search.main([HELD.symbol], env) == 0

    assert (tmp_path / "grid_search" / "opening-range-LSE-3LGO.jsonl").is_file()
    with pytest.raises(ValueError, match="NOPE"):
        grid_orb_search.main(["NOPE"], env)
