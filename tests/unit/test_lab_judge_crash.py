"""The crash read of the one daily book (PLUMB 9a-i), against a separate calculation."""

from __future__ import annotations

import numpy as np
import pytest

from lab import judge_book, judge_crash

CAPITAL = 1_000_000


def _book(seed: int) -> judge_book.Book:
    """A planted account of 200 days of whole-pence closes."""
    steps = np.random.default_rng(seed).integers(-30_000, 30_000, 200)
    return judge_book.Book(tuple((CAPITAL + np.cumsum(steps)).tolist()), np.zeros(200))


def _separate(equity: tuple[int, ...], first: int, last: int) -> int:
    """The worst fall in the span by every pair of days, from the close before it."""
    days = [equity[first - 1] if first else CAPITAL, *equity[first : last + 1]]
    return max(days[i] - days[j] for i in range(len(days)) for j in range(i, len(days)))


def test_each_crash_is_read_against_the_whole_capital_and_one_never_traded_through_is_untested(  # noqa: E501 - the check is named by the card
) -> None:
    """In 10 books each fall equals the pairwise one to the penny, as a share of the capital given,
    never of what was held; a crash before trading or before the history is untested with why; a
    fall read against the size held, on purpose, is caught; a gap costs its share of each day."""
    for seed in range(10):
        book = _book(seed)
        crashes = [
            judge_crash.Crash("a", 60, 90),
            judge_crash.Crash("b", 100, 100),
            judge_crash.Crash("c", 5, 30),
            judge_crash.Crash("d", 20, 40),
        ]
        got = judge_crash.falls(book, CAPITAL, crashes, trading_from=10, history=25)
        for read, crash in zip(got[:2], crashes[:2], strict=True):
            worst = _separate(book.equity, crash.first, crash.last)
            assert read == judge_crash.Fall(crash.name, worst, worst / CAPITAL)
        assert [type(r) for r in got[2:]] == [judge_crash.Untested] * 2
        assert "before trading" in got[2].why and "history" in got[3].why  # type: ignore[union-attr]
    assert judge_crash.falls(book, CAPITAL, [judge_crash.Crash("e", 0, 0)], 0, 0) == [
        judge_crash.Fall(
            "e", max(0, CAPITAL - book.equity[0]), max(0, CAPITAL - book.equity[0]) / CAPITAL
        )
    ]
    with pytest.raises(ValueError, match="crash x: 5..300"):
        judge_crash.falls(book, CAPITAL, [judge_crash.Crash("x", 5, 300)], 0, 0)
    held = [CAPITAL // 2 + 5 * d for d in range(200)]
    want = [(h * 1_000 + 5_000) // 10_000 / CAPITAL for h in held]
    assert judge_crash.gaps(book, held, CAPITAL, 1_000) == want
    with pytest.raises(ValueError, match="days held"):
        judge_crash.gaps(book, held[:3], CAPITAL, 1_000)


def _grown(fall: float) -> judge_book.Book:
    """A book grown five-fold by day 59, then falling `fall` of its peak over days 60-90."""
    top = 5 * CAPITAL
    rise = np.linspace(CAPITAL, top, 60)
    down = np.linspace(top, top * (1 - fall), 31)[1:]
    held = np.full(109, top * (1 - fall))
    equity = np.rint(np.concatenate([rise, down, held])).astype(np.int64)
    return judge_book.Book(tuple(equity.tolist()), np.zeros(200))


def test_a_five_per_cent_fall_on_a_grown_account_reads_five_per_cent() -> None:
    """The crash rung reads a fall from the account's peak: 5% on a five-fold book passes, 30%
    is refused, and a book that never grew reads as before."""
    from lab import judge_rung_crash as rung

    named = [judge_crash.Crash("planted", 60, 90)]
    assert rung.read(_grown(0.05), CAPITAL, named) is rung.Verdict.SURVIVED
    assert rung.read(_grown(0.30), CAPITAL, named) is rung.Verdict.FAILED
    assert rung.passes("crash-25", range(5), 1.0) == 0
    assert rung.passes("crash-15", range(5), 1.0) == 5


def test_a_fall_that_ended_before_a_named_crash_is_not_charged_to_it_and_one_inside_it_still_fails() -> (  # noqa: E501 - the check is named by the card
    None
):
    """An account that rose 30%, fell 21.5% from that high and then stood still through the named
    days lost nothing in the crash: survived. One that fell 21% inside the named days: refused."""
    from lab import judge_rung_crash as rung

    named = [judge_crash.Crash("planted", 60, 90)]
    before = [
        *np.linspace(CAPITAL, 1.3 * CAPITAL, 30),
        *np.linspace(1.3 * CAPITAL, 1.02 * CAPITAL, 30),
        *([1.02 * CAPITAL] * 140),
    ]
    inside = [
        *([CAPITAL] * 60),
        *np.linspace(CAPITAL, 0.79 * CAPITAL, 31),
        *([0.79 * CAPITAL] * 109),
    ]
    fell_before = judge_book.Book(tuple(int(x) for x in before), np.zeros(200))
    fell_inside = judge_book.Book(tuple(int(x) for x in inside), np.zeros(200))
    assert rung.read(fell_before, CAPITAL, named) is rung.Verdict.SURVIVED
    assert rung.read(fell_inside, CAPITAL, named) is rung.Verdict.FAILED


def test_an_account_that_has_already_lost_is_never_safer_in_a_crash_than_one_that_has_not() -> None:
    """The same 22% fall inside the crash on an account whole, grown by half and down by a third to
    its dearer costs: refused in all three, a fall of what it held (RB-655). At 19% none is."""
    from lab import judge_rung_crash as rung

    named = [judge_crash.Crash("planted", 60, 90)]
    for fall, said in ((0.22, rung.Verdict.FAILED), (0.19, rung.Verdict.SURVIVED)):
        for stands in (1.0, 1.5, 0.65):
            path = np.r_[np.linspace(1, stands, 59), np.linspace(1, 1 - fall, 32) * stands]
            path = np.r_[path, np.full(109, path[-1])]
            book = judge_book.Book(tuple(int(x) for x in path * CAPITAL), np.zeros(200))
            assert rung.read(book, CAPITAL, named) is said, (fall, stands)
    gone = judge_book.Book((CAPITAL,) * 50 + (0,) * 150, np.zeros(200))
    assert rung.read(gone, CAPITAL, named) is rung.Verdict.FAILED, "nothing left is no survivor"
