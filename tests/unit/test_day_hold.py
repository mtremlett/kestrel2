"""The ten-trading-day hold of a five-times line (his 22 Dec ruling on five-times funds)."""

from datetime import date

from desk.day_hold import overheld
from desk.lines import Line
from desk.strategy import Action, Decision


def test_a_five_times_holding_is_sold_on_its_tenth_trading_day_and_a_plain_one_is_not() -> None:
    """A five-times line is sold on its tenth trading day on its venue's calendar; plain is not."""
    five, plain = Line("F", "LSE", "GBP", 5), Line("P", "LSE", "GBP", 1)
    lines = {"F": five, "P": plain}
    held = {"F": ("trend", date(2026, 12, 1)), "P": ("trend", date(2026, 12, 1))}
    assert overheld(held, lines, date(2026, 12, 14)) == ()
    sale = Decision("trend", "F", date(2026, 12, 15), Action.SELL)
    assert overheld(held, lines, date(2026, 12, 15)) == (sale,)
    late = {"F": ("swing", date(2026, 12, 21))}
    assert overheld(late, lines, date(2027, 1, 6)) == ()
    assert overheld(late, lines, date(2027, 1, 7)) == (
        Decision("swing", "F", date(2027, 1, 7), Action.SELL),
    )
