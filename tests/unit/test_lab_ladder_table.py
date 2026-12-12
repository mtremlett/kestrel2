"""The ladder table's baskets: a basket's stress is its own pooled book's worst."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from test_lab_stress import GFC, MAY, _flash, _stress

from lab import stress
from lab.rung import Answer
from lab.stress import Stressed


def _lost(book: Stressed, pounds: int, episode: int = 1) -> Stressed:
    """The line's book with `pounds` lost in one episode and every other untested, no gap."""
    seen = tuple(
        replace(r, made=-Decimal(pounds) if n == episode else None)
        for n, r in enumerate(book.episodes)
    )
    return replace(book, episodes=seen, gap=None)


def test_a_baskets_stress_is_its_pooled_books_worst_never_its_worst_lines() -> None:
    book = _stress(_flash())
    limit = stress.STRESS_LIMIT * book.share
    bad, idle = _lost(book, int(limit * 3 / 2)), _lost(book, 0, 1)
    #: a line alone breaches; three lines, one at fault, lose a third of it in the pooled book
    assert bad.judged()[0] is Answer.FAIL
    assert stress.pooled([bad, idle, idle]).judged()[0] is Answer.PASS
    breach = stress.pooled([bad, bad, bad]).judged()
    assert breach[0] is Answer.FAIL and MAY in breach[1] and "untested" in breach[1]
    #: no line through an episode: untested, said, never a pass
    none = replace(bad, episodes=tuple(replace(r, made=None) for r in bad.episodes))
    assert stress.pooled([bad, none]).untested == (GFC, *stress.pooled([bad, none]).untested[1:])
    assert stress.pooled([none, none]).judged()[0] is Answer.THIN
    gap = _stress(_flash()).gap
    assert (
        gap is not None
    )  #: a black swan takes every line's night: the sum of them, over the lines
    both = stress.pooled(
        [replace(bad, gap=gap), replace(idle, gap=replace(gap, lost=gap.lost * 3))]
    )
    assert both.gap is not None and both.gap.lost == gap.lost * 2
