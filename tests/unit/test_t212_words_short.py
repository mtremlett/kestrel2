"""A Trading 212 holding's message is two short lines when nothing else is so (RB-705)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from desk.store import Bar
from desk.t212_one import Mind, One, Seen, decide
from desk.t212_seen import Pending
from desk.t212_track import Holding, Plan
from desk.t212_words import message, row

D = Decimal
TODAY = date(2026, 12, 21)
AT = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)
FRESH = ("", "Price 3 min old.")


def _one(price: str, stops: Pending | None, was: Mind | None = None, at: datetime = AT) -> One:
    """One look at ten made-up shares bought at 100, with an agreed stop at 97."""
    held = Holding("X", "TST", D(10), D(100), date(2026, 12, 1), "GBP")
    bar = Bar(TODAY, D(100), D(100), D(100), D(100), 1)
    targets = (D(104), D(108), D(112))
    plan = Plan(held, bar, D(2), D(97), D(4), targets, 0, D(0), D(0), D(97))
    return decide(Seen(at, TODAY, held, D(price), stops, plan), was)


def test_a_holdings_message_is_two_short_lines_and_what_is_wrong_is_never_left_out() -> None:
    was = _one("100", ((D(97), D(10)),)).after(delivered=True)
    one = _one("100", (), was, AT + timedelta(minutes=3))  #: he has cancelled his stop since
    said = message(one, FRESH)
    rows = said.splitlines()
    assert len(rows) == 2, f"{len(rows)} lines, two at the most: {said}"
    assert all(len(r) <= 90 for r in rows), rows
    assert rows[0] == "T212 TST £100.00: SET STOP TO £97.00 on all 10 shares"
    assert "Price 3 min old" in rows[1] and "£97.00" in rows[1] and "£30.00" in rows[1], rows
    # the table he is sent twice a day still holds every fact the message no longer says
    table = row(one, FRESH)
    assert "Held: 10 shares at £100.00." in table and "Your own stop: none pending." in table
    # what did not reach him, and a stop order that cannot be read, are told, five lines at most
    lost = _one("96", ((D(97), D(10)),)).after(delivered=False)
    late = message(_one("99", ((D(90), D(10)),), lost, AT + timedelta(minutes=3)), FRESH)
    assert "AT ITS STOP: £97.00, with the price £96.00." in late and "SENT LATE" in late
    assert len(late.splitlines()) <= 5, late
    blind = message(_one("100", None), FRESH)
    assert "Your own stop: cannot be read from here." in blind, blind
    # the pounds are those from today's price to the stop; a price at the stop is still told
    assert "losing £30.00 from the price" in rows[1], rows
    under = message(_one("96", ((D(97), D(10)),)), FRESH)
    assert "AT ITS STOP" in under, under
