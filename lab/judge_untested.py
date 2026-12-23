"""The one rule for a crash answer, read by the board's road and the planted road alike."""

from __future__ import annotations

from lab import judge_book, judge_crash, judge_rung_crash


def clears(
    book: judge_book.Book,
    capital: int,
    crashes: list[judge_crash.Crash],
    got: judge_rung_crash.Verdict | None = None,  #: the rung's answer, where already read
) -> bool:
    """THE ONE RULE for both roads (his 23 Dec, O742): survived, or untested only by crashes that
    are no part of the book (none named, or put at day 0 to 0 as before its prices). A named
    crash the
    book should have traded through and did not is shut, never a label."""
    got = got or judge_rung_crash.read(book, capital, crashes)
    if got is not judge_rung_crash.Verdict.UNTESTED:
        return got is judge_rung_crash.Verdict.SURVIVED
    placed = [c for c in crashes if c.last]  #: over before its prices is put at 0 to 0, no other
    falls = judge_crash.falls(
        book, capital, placed, judge_rung_crash.TRADING_FROM, judge_rung_crash.HISTORY
    )
    return not any(isinstance(f, judge_crash.Untested) for f in falls)
