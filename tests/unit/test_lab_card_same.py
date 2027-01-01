"""card_same: the frozen rows' holdings kept and compared before and after a change."""

from datetime import date

import numpy as np
import pytest

from lab import card_same

DAYS = tuple(date(2025, 11, d) for d in (3, 4, 5, 6, 7))
SEALED = date(2025, 11, 7)  #: the sealed last year opens here: never kept, never compared
FUNDS: tuple[str, ...] = (
    "SPY",
    "GLD",
    "SHY",
)  #: the board's order: the market, the row's fund, cash


def _holdings(moved: str = "", on: int = 0) -> card_same.Holdings:
    rows = {}
    for name in ("g1", "g2", "g3"):
        decided = np.zeros((len(DAYS), 3), dtype=np.int64)
        decided[1:, 0] = 1_000_000
        if name == moved:
            decided[on, 1] = 500_000
        rows[name] = (DAYS, FUNDS, decided)
    return rows


def test_a_moved_holding_is_named_by_row_and_session_and_other_bars_are_refused() -> None:
    before = card_same.kept(_holdings(), bars="bars-a", sealed=SEALED)
    assert card_same.Kept.parse(before.text()) == before
    after = card_same.kept(_holdings("g2", 2), bars="bars-a", sealed=SEALED)
    said = card_same.compare(before, after)
    assert said["g1"] == said["g3"] == "the same"
    assert said["g2"].startswith("moved from 2025-11-05") and "new try" in said["g2"]
    sealed = card_same.kept(_holdings("g2", 4), bars="bars-a", sealed=SEALED)
    assert set(card_same.compare(before, sealed).values()) == {"the same"}
    dropped = card_same.kept(
        {n: h for n, h in _holdings().items() if n != "g3"}, bars="bars-a", sealed=SEALED
    )
    assert card_same.compare(before, dropped)["g3"].startswith("in one record alone")
    with pytest.raises(ValueError, match="bars"):
        card_same.compare(before, card_same.kept(_holdings(), bars="bars-b", sealed=SEALED))
