"""Recovery leaves a line under its one stop at the level the book kept, never at a wrong one."""

from __future__ import annotations

from decimal import Decimal

from desk import running_parts
from desk.paper import Resting
from desk.placing_parts import Stop


def _resting(level: str) -> Resting:
    """One stop of the desk's own resting for 10 shares at level."""
    return Resting(
        broker_id="9001",
        number="7",
        client="1",
        account="DU1",
        symbol="AAPL",
        action="SELL",
        shares=Decimal(10),
        kind="STP",
        contract="265598",
        ref="b1-stop",
        state="Submitted",
        left=Decimal(10),
        level=Decimal(level),
    )


def test_recovery_puts_a_stop_resting_at_the_wrong_level_back_at_the_level_the_book_kept() -> None:
    """10 held, kept 45, resting 4.5: one stop for 10 at 45; resting 45: left as it is."""
    kept = Stop(Decimal(10), Decimal(45), "b1-stop")
    wrong = running_parts._due(Decimal(10), [_resting("4.5")], [], {"b1"}, kept)
    assert wrong == (kept,)
    right = running_parts._due(Decimal(10), [_resting("45")], [], {"b1"}, kept)
    assert right == ()
    assert running_parts._due(Decimal(10), [_resting("4.5")], [], {"b1"}, None) == ()
