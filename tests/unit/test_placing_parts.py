"""The stop a line is moved to: one resting stop moves to the floored level, and a lone stop
the broker does not hold resting is refused in words naming its reference and state."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest
from test_paper import AAPL_STOP
from test_reports import CENT

from desk import placing_parts
from desk.lines import LINES
from desk.listing import Listing

LISTED = Listing(next(x for x in LINES if x.symbol == "ISF"), "2", "LSEETF", 1, CENT)


def test_a_lone_stop_not_resting_is_refused_naming_its_reference_and_state() -> None:
    held = Decimal(5)
    moved = placing_parts.moved(LISTED, held, [AAPL_STOP], Decimal("170.456"))
    assert (moved.shares, moved.level, moved.ref) == (held, Decimal("170.45"), AAPL_STOP.ref)
    ending = replace(AAPL_STOP, state="PendingCancel")
    with pytest.raises(ValueError, match=f"{AAPL_STOP.ref} is PendingCancel"):
        placing_parts.moved(LISTED, held, [ending], Decimal("170.456"))
    with pytest.raises(ValueError, match="2 stops and 5 shares, none moved$"):
        placing_parts.moved(LISTED, held, [AAPL_STOP, AAPL_STOP], Decimal(170))
