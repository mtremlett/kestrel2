"""Contract test of desk/command_parts.Found: what a rehearsal names as changed."""

from decimal import Decimal

from desk.command_parts import Found
from desk.paper import Account, Resting


def _order(broker_id: str, state: str, level: str = "10") -> Resting:
    return Resting(
        broker_id, broker_id, "1", "DU1", "ABC", "SELL", Decimal(5), "STP", "7", broker_id,
        state, Decimal(5), Decimal(level),
    )  # fmt: skip


def test_the_rehearsal_calls_an_order_the_broker_ended_never_still_working() -> None:
    """Its own order listed Cancelled is not working; a found one now Cancelled is named ended."""
    found = Account((), (_order("f", "PreSubmitted"),))
    now = Account((), (_order("f", "Cancelled"), _order("m", "Cancelled")))
    words = Found(frozenset(), frozenset({"f"})).changes(found, now)
    assert words == ["a held line's order f (ABC) has ended: Cancelled"]
    working = Account((), (_order("f", "PreSubmitted"), _order("m", "Submitted")))
    assert Found(frozenset(), frozenset({"f"})).changes(found, working) == [
        "its own order m (ABC) is still working"
    ]
