"""RB-407 (d): the recent-window rung refuses or halves, never chooses; and a count of the ladder
made before it was asked proves nothing."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from lab import judge, judge_book, judge_counted, judge_market, judge_rung_luck, judge_rung_recent
from lab.judge_rung_recent import Read
from lab.worlds import YEAR, dates

MARKS = dict(judge_rung_recent.RECENT_MARKS)
YEARS = 20
DAYS = dates(YEARS * YEAR + 1)[1:]


def _noise(seed: int, sharpe: float, years: int = YEARS) -> np.ndarray:  # type: ignore[type-arg]
    """Days at 1% risk whose own yearly Sharpe is exactly `sharpe`, so no draw decides a test."""
    x = np.random.default_rng(seed).standard_normal(years * YEAR)
    x = (x - x.mean()) / x.std()
    return np.asarray(0.01 * (x + sharpe / YEAR**0.5))


def _plain(days: int) -> judge_market.Plain:
    """A steadily falling market, so what refuses here is the years, never the yardsticks."""
    flat = np.random.default_rng(99).standard_normal(days)
    flat = 0.01 * (flat - flat.mean()) - 0.001
    return judge_market.Plain(flat, flat, np.cumprod(1 + flat))


def _asked(book: np.ndarray, days: tuple[date, ...] = DAYS) -> Read | None:  # type: ignore[type-arg]
    return judge_rung_recent.read(judge_book.Book((), book), days, _plain(len(book)))


def test_an_edge_that_lived_in_one_old_stretch_alone_is_refused_though_luck_passes_it() -> None:
    """Fifteen strong years then five of slow loss: luck's mark is cleared on the whole history,
    and this rung refuses; the same edge all through is passed."""
    old = np.concatenate((_noise(1, 1.8, 15), _noise(2, -0.4, 5)))
    book = judge_book.Book((), old)
    assert judge_rung_luck.stands(book, 100, dict(judge_rung_luck.LUCK.marks))
    got = _asked(old)
    assert got is not None and got.changed is not None and got.changed < MARKS["same"]
    assert not judge_rung_recent.passes(got, MARKS)
    assert judge_rung_recent.passes(
        _asked(np.concatenate([_noise(s, 1.2, 5) for s in range(4)])), MARKS
    )


def test_a_rule_with_too_few_recent_years_or_none_before_them_is_never_passed() -> None:
    """Under five whole years nothing is read; five and none before cannot be the same as before."""
    four, five = 4 * YEAR, 5 * YEAR
    assert _asked(_noise(1, 1.5, 4), DAYS[-four:]) is None
    assert not judge_rung_recent.passes(None, MARKS)
    late = [n for n, d in enumerate(DAYS) if d.year > DAYS[-1].year - 5]
    alone = _asked(_noise(1, 1.5, 20)[late], tuple(DAYS[n] for n in late))
    assert alone is not None and alone.changed is None and len(late) <= five + 10
    assert not judge_rung_recent.passes(alone, MARKS)


@pytest.mark.parametrize(
    ("got", "said"),
    [
        (Read(3, -1.99, 0.0), True),
        (Read(2, 0.5, 1.0), False),  #: two years of five up
        (Read(5, -2.0, 1.0), False),  #: no longer the same strategy
        (Read(5, 0.0, -0.01), False),  #: behind a plain yardstick
        (Read(5, float("nan"), 1.0), False),
        (Read(5, 0.0, float("nan")), False),
        (Read(5, 0.0, None), False),
    ],
)
def test_each_part_alone_refuses_and_a_figure_that_is_no_number_is_a_no(
    got: Read, said: bool
) -> None:
    assert judge_rung_recent.passes(got, MARKS) is said


def test_the_recent_years_only_ever_halve_a_size_or_take_it_all(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for changed, part in ((3.0, 1.0), (-0.99, 1.0), (-1.0, 0.5), (-1.9, 0.5)):
        monkeypatch.setattr(judge_rung_recent, "own", lambda _, c=changed: Read(5, c, 1.0))
        assert judge_rung_recent.share(None) == part  # type: ignore[arg-type]
    for got in (None, Read(5, None, 1.0), Read(5, float("nan"), 1.0)):
        monkeypatch.setattr(judge_rung_recent, "own", lambda _, g=got: g)
        assert judge_rung_recent.share(None) == 0.0  # type: ignore[arg-type]


def test_the_200_day_rule_holds_the_market_only_over_its_average_and_reads_no_later_close() -> None:
    known = np.concatenate((np.linspace(100, 200, 300), np.linspace(200, 100, 300)))
    market = np.full(600, 0.01)
    held = judge_market.over_average(market, known) > 0
    assert not held[:199].any() and held[199:300].all() and not held[450:].any()
    later = known.copy()
    later[400:] = 1000.0
    assert (judge_market.over_average(market, later)[:400] == market[:400] * held[:400]).all()


def test_a_book_behind_the_200_day_rule_at_equal_risk_is_told_behind_and_a_blank_day_unread() -> (
    None
):
    """The 200-day rule itself less a small charge is behind it; the rule at half size is level."""
    trend = 0.0006 * np.sign(np.sin(np.arange(5000) / 150)) + _noise(3, 0.0, 20)[:5000]
    known = np.concatenate(([1.0], np.cumprod(1 + trend)[:-1]))
    plain = judge_market.Plain(trend, trend / 2, known)
    rule = judge_market.over_average(trend, known)
    level = judge_market.beside_plain(rule / 2, plain._replace(holding=rule))
    charged = judge_market.beside_plain(rule - 0.0002 * (rule != 0), plain._replace(holding=rule))
    assert level == 0.0 and charged is not None and charged < 0
    blank = rule.copy()
    blank[10] = np.nan
    assert judge_market.beside_plain(blank, plain) is None


def test_the_door_finds_the_recent_rungs_frozen_answers_right() -> None:
    """Fixed before the rung was first run; it owns every market it must refuse."""
    placed = judge_rung_recent.placed()
    assert judge.faults(placed.rung, judge.DOOR_COLUMNS["recent"]) == []
    assert "weak" in placed.weak


def test_a_count_that_never_asked_the_recent_rung_leaves_the_ladder_unproven(
    tmp_path: Path,
) -> None:
    """The frozen pass-rate bands cannot go stale unseen: no strategy is on trial or passed on a
    count made without this rung, or on one outside the bands."""
    at = datetime(2026, 12, 21) + timedelta(hours=1)
    asked = [name for name in judge_counted.landed() if name != "recent"]
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, [], at, asked)
    assert judge_counted.standing(tmp_path).why == "counted without asking recent"
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, ["edge-1.0 misses its bands"], at)
    assert not judge_counted.standing(tmp_path).proven
