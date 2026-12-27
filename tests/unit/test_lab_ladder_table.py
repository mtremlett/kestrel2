"""The ladder table's baskets: a basket's stress is its own pooled book's worst."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_ladder import EDGE, ISF, VUSA, _door, _set, shares_once  # noqa: F401 - used by name
from test_lab_stress import GFC, MAY, _flash, _stress

from lab import (
    basket,
    ladder,
    ladder_pool,
    ladder_set_simple,
    ladder_table,
    stress,
    trials,
    verdict,
    weather,
)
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


def test_publishing_a_judged_set_judges_no_line_again(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Red record: EPON's pass judged its last cell 19:37 and published 22:55, one core busy. The
    workers hand back each line's first rung and stress book; the basket pools those, and its row
    equals the one made by judging every line again."""
    monkeypatch.setattr(verdict, "EASED", True)
    door, done = _door({VUSA: EDGE, ISF: EDGE}), _set(VUSA, ISF)
    rule = done[0].strategy
    again = ladder_table.baskets(door, {}, done, [rule], ladder.FIRST)
    monkeypatch.setitem(ladder_pool._held, "bars", door)
    monkeypatch.setitem(ladder_pool._held, "pounds", {})
    register = tmp_path / "x.trials.jsonl"
    trials.start(register)
    trials.ask(register, ladder.FIRST.question)
    trials.enter(register, ladder.FIRST.question, [trials.name(c) for c in done])
    at = datetime(2026, 12, 1, tzinfo=UTC)
    task: ladder_pool.Task = (done, done, (ladder.FIRST.tag, 1, False), [None, None], at, tmp_path)
    _, handed = ladder_pool._group(task)
    assert set(handed.firsts) == set(done) and len(handed.books) == 2

    def never(*_: object) -> None:
        raise AssertionError("a line judged again at publishing")

    monkeypatch.setattr(verdict, "ready", never)
    monkeypatch.setattr(stress, "judge", never)
    assert ladder_table.baskets(door, {}, done, [rule], ladder.FIRST, 0, handed) == again


def test_a_basket_whose_rule_names_a_weather_pools_only_that_weathers_trades(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A rule in `ladder_set_simple.WEATHER` is pooled on the trades bought after its weather's
    label alone and its market read over those days; a rule not named is pooled whole."""
    monkeypatch.setattr(verdict, "EASED", True)
    door, done = _door({VUSA: EDGE, ISF: EDGE}), _set(VUSA, ISF)
    rule, seen = done[0].strategy, []
    monkeypatch.setattr(basket, "row", lambda *a: seen.append((a[2], a[5])))
    ladder_table.baskets(door, {}, done, [rule], ladder.FIRST)
    whole, against = seen.pop()
    assert not against.weathered and all(v.trades for v in whole)

    monkeypatch.setitem(ladder_set_simple.WEATHER, rule, weather.UP)
    ladder_table.baskets(door, {}, done, [rule], ladder.FIRST)
    kept, against = seen.pop()
    assert against.weathered
    for v, w in zip(kept, whole, strict=True):
        labels = weather.named(door(v.key.cell.line))
        assert v.trades and len(v.trades) <= len(w.trades)
        assert {weather.decided(labels, p.held[0]) for p in v.trades} == {weather.UP}
