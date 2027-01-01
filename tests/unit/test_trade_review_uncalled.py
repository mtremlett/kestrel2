"""Two readings nothing ran are gone; the review and the clean-run reading the desk runs stay."""

from __future__ import annotations

from desk import conformance_tape, trade_review


def test_the_two_readings_nothing_runs_are_gone_and_what_the_desk_runs_stays() -> None:
    assert not hasattr(trade_review, "of_trip"), "the unused round-trip builder is still here"
    assert not hasattr(conformance_tape, "last_clean"), "the unused last clean time is still here"
    assert callable(trade_review.judged) and callable(trade_review.week)
    assert callable(conformance_tape.lines_proven)
