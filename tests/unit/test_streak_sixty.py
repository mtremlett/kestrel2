"""After FIRST-LIGHT the sixty further sessions are counted, and one bad day does not undo it."""

from __future__ import annotations

from test_streak import _days

from desk import streak


def test_the_sixty_sessions_after_first_light_are_counted_and_a_bad_day_does_not_undo_it() -> None:
    """The A-GATE's second criterion (NORTH_STAR G2): of the latest sixty sessions after the first
    ten in a row, 57 counted, the last 20 all, and none on which the book was not known."""
    said = streak.count(_days("NC" + "C" * 9 + "C" * 20 + "N" + "C" * 5)).says()
    assert "FIRST-LIGHT" in said and "26 of 60" in said and "25 counted" in said, said
    ten = "C" * 10
    cases = {
        ten + "C" * 59: False,  # fifty-nine sessions
        ten + "NNN" + "C" * 57: True,
        ten + "C" * 57 + "NNN": False,  # the last twenty not all counted
        ten + "NNNN" + "C" * 56: False,  # fifty-six counted
        ten + "M" + "C" * 59: False,  # a day the desk did not know what it held
        ten + "M" + "C" * 60: True,  # that day is before the latest sixty
        "C" * 9 + "N" + "C" * 9: False,  # no ten in a row yet
    }
    for shape, met in cases.items():
        assert streak.count(_days(shape)).sixty_met is met, shape
