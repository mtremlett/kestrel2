"""card_same: the frozen rows' holdings kept and compared before and after a change."""

from dataclasses import replace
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
SERIES = {"US:SPY": "a", "US:GLD": "a", "US:SHY": "a"}  #: the bars each record read, digested


def _holdings(moved: str = "", on: int = 0) -> card_same.Holdings:
    rows = {}
    for name in ("g1", "g2", "g3"):
        decided = np.zeros((len(DAYS), 3), dtype=np.int64)
        decided[1:, 0] = 1_000_000
        if name == moved:
            decided[on, 1] = 500_000
        closes = np.full((len(DAYS), 3), 10_000, dtype=np.int64)  #: pence, the same each day
        fills = np.full((len(DAYS), 3), 10_100, dtype=np.int64)  #: filled a day later, dearer
        rows[name] = card_same.Trades(
            DAYS,
            FUNDS,
            decided,
            closes,
            same_close=False,
            fills=fills,
            fixed=False,
            decides=None,
            warm=1,
        )
    return rows


def test_a_moved_holding_is_named_by_row_and_session_and_other_bars_are_refused() -> None:
    before = card_same.kept(_holdings(), series=SERIES, sealed=SEALED)
    assert card_same.Kept.parse(before.text()) == before
    after = card_same.kept(_holdings("g2", 2), series=SERIES, sealed=SEALED)
    said = card_same.compare(before, after)
    assert said["g1"] == said["g3"] == "the same"
    assert said["g2"].startswith("moved from 2025-11-05") and "new try" in said["g2"]
    sealed = card_same.kept(_holdings("g2", 4), series=SERIES, sealed=SEALED)
    assert set(card_same.compare(before, sealed).values()) == {"the same"}
    dropped = card_same.kept(
        {n: h for n, h in _holdings().items() if n != "g3"}, series=SERIES, sealed=SEALED
    )
    assert card_same.compare(before, dropped)["g3"].startswith("in one record alone")
    changed = {name: "b" for name in SERIES}
    with pytest.raises(ValueError, match="bars differ"):
        card_same.compare(before, card_same.kept(_holdings(), series=changed, sealed=SEALED))
    other = {"US:TLT": "a"}
    with pytest.raises(ValueError, match="no series in common"):
        card_same.compare(before, card_same.kept(_holdings(), series=other, sealed=SEALED))


def test_a_change_of_fill_price_sum_or_days_moves_the_row_from_that_session() -> None:
    base = replace(_holdings()["g2"], decides=np.ones(len(DAYS), dtype=bool))  #: may trade all
    before = card_same.kept(_holdings() | {"g2": base}, series=SERIES, sealed=SEALED)
    assert base.fills is not None
    fills = base.fills.copy()
    fills[2, 0] += 1  #: one day's trade a penny dearer
    no_trade = np.ones(len(DAYS), dtype=bool)
    no_trade[3] = False  #: a day it may not trade
    for changed, first in (
        (replace(base, fills=fills), "2025-11-05"),
        (replace(base, fixed=True), "2025-11-03"),
        (replace(base, decides=no_trade), "2025-11-06"),
    ):
        after = card_same.kept(_holdings() | {"g2": changed}, series=SERIES, sealed=SEALED)
        said = card_same.compare(before, after)
        assert said["g2"].startswith(f"moved from {first}"), (first, said)
        assert said["g1"] == said["g3"] == "the same"
