"""The lifecycle watch: a notice on a line the desk holds or researches is an alert (BIC-11)."""

from __future__ import annotations

from datetime import date

from desk import lifecycle
from desk.lifecycle import Kind, Notice
from desk.lines import LINES


def test_an_issuer_closure_on_a_held_line_raises_an_alert() -> None:
    held, studied, other = LINES[0], LINES[1], LINES[2]
    day = date(2026, 12, 31)
    notices = [
        Notice(held.symbol, Kind.CLOSURE, day, "the issuer's notice"),
        Notice(studied.symbol, Kind.REDEMPTION, day, "the exchange"),
        Notice(other.symbol, Kind.ISA_CHANGE, day, "the ISA manager"),
        Notice("NOSUCH", Kind.CLOSURE, day, "the issuer's notice"),
    ]
    assert lifecycle.alerts(notices, [held], [studied]) == (
        f"LIFECYCLE {held.symbol} (held): issuer closure on 2026-12-31, per the issuer's notice",
        f"LIFECYCLE {studied.symbol} (researched): compulsory redemption on 2026-12-31,"
        " per the exchange",
    )
    assert lifecycle.alerts([], [held], [studied]) == ()
