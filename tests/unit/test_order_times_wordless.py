"""Every order that ended without a fill has the broker's own words kept beside it; one that
has none is named, so a stall nobody can explain is found the day it happens."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from desk import order_times, paper

T0 = datetime(2026, 12, 21, 8, 5, tzinfo=UTC)


def test_an_order_that_ended_unfilled_with_none_of_the_brokers_words_kept_is_named(
    tmp_path: Path,
) -> None:
    """21 Dec 2026: VUSA's sale was accepted and never filled, and nothing kept said why. A filled
    order needs no words; an unfilled one with the broker's words is accounted for; an unfilled
    one cancelled, or never answered, with none kept is named, in the order they were sent. A day
    kept before the broker's words were (#6485) has none: each of its unfilled orders is named."""
    stamps = iter(T0 + timedelta(seconds=s) for s in range(20))
    for order_id, events, said in (
        ("filled", ("sent", "fill"), ()),
        ("told", ("sent", "cancelled"), ("Cancelled",)),
        ("silent", ("sent", "cancelled"), ()),
        ("never", ("sent",), ()),
    ):
        times = order_times.Times(lambda: next(stamps), paper.DESK)
        for event in events:
            times.note(event, "5" if event == "fill" else "")
        times.words.update({word: T0.isoformat() for word in said})
        times.keep(tmp_path, order_id)
    assert order_times.wordless(tmp_path) == ("silent", "never")
    (tmp_path / order_times.WORDS).unlink()
    assert order_times.wordless(tmp_path) == ("told", "silent", "never")
