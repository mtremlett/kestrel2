"""The walk-forward rung lets a true edge through at the frozen rate at the luck rung's own mark."""

from __future__ import annotations

import inspect
from collections.abc import Iterator, Mapping
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import numpy as np
import pytest
from books_once import books_once
from numpy.typing import NDArray

from lab import (
    judge_again,
    judge_board,
    judge_catalogue,
    judge_final,
    judge_luck,
    judge_rates,
    judge_rung_luck,
    judge_rung_walk,
    judge_strategies,
    known_answers,
    rulebook,
    variants,
    worlds,
)
from lab.judge_holdings import Holdings
from lab.judge_kept import Store
from lab.judge_planted import planted_market
from lab.worlds import YEAR

market = judge_rung_walk.planted_market


def _live(lived: list[int]) -> bool:
    lived.append(1)
    return True


@pytest.mark.parametrize(("edge", "least", "most"), [(1.0, 165, 200), (0.0, 0, 2)])
def test_the_walk_mark_lets_a_true_edge_through_at_the_frozen_rate_and_no_edge_no_more_than_luck(
    edge: float, least: int, most: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Over 25 years (20 not chosen on) a true 1.0 passes in 165 of 200 or more and no edge in 2 of
    200 at most (the luck rung's own false passes), at the luck rung's own mark, never lowered:
    the walk is shown every year after the fifth, so a true edge's figure grows with them."""
    assert dict(judge_rung_walk.WALK_MARKS)["mark"] == 3.16 and judge_rung_walk.OWN_YEARS == 5
    books_once(monkeypatch)
    passed = judge_rung_walk.planted_passes(Store(judge_board.PROOFS / "walk_planted"), edge)
    assert least <= passed <= most, (edge, passed)


def test_the_walk_rungs_planted_count_is_lived_once_for_its_code_and_read_back_after(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """RB-931: the walk's planted count is kept under what made it; asked again it is read back."""
    lived: list[int] = []

    def fitted(*_: object) -> bool:
        lived.append(1)
        return True

    monkeypatch.setattr(judge_rung_walk, "fitted", fitted)
    first = judge_rung_walk.planted_passes(Store(tmp_path), 1.0)
    second = judge_rung_walk.planted_passes(Store(tmp_path), 1.0)
    assert first == second == judge_rung_walk.PLANTED_WORLDS == 200
    assert len(lived) == 200, f"the markets were lived {len(lived)} times"
    judge_rung_walk.planted_passes(Store(tmp_path), 0.0)
    assert len(lived) == 400, "an edge of its own is counted on its own"


def test_the_walk_refuses_no_rule_of_one_setting_but_one_too_good_unread_or_decided_on_later_days(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """O723, his 23 Dec: such a rule chose nothing on past years, so there is no choice to try on
    later ones. Its figure is told, under any mark, and refuses nothing. What is a fault in the
    book, not a weak rule, is refused as before, and a rule of settings is still walked."""
    h, mark = SimpleNamespace(name="g2067"), {"mark": 3.16}
    for figure, passes in ((-1.0, True), (0.4, True), (3.2, True), (None, False)):
        monkeypatch.setattr(judge_rung_walk, "read", lambda *_, f=figure: (f, 3.16))
        assert judge_rung_walk.holdings(cast("Any", h), mark) is passes, figure

    #: a name nobody proved fixed is walked: a variant, a search's or a catalogue rule, a card's
    #: id in another case, and one that is not there
    for name in ("bollinger_pullback[length=15]", "risk trend", "donchian_fade_chop", "G2067", "?"):
        picked = SimpleNamespace(name=name)
        for figure, passes in ((0.4, False), (3.15, False), (3.16, True), (None, False)):
            monkeypatch.setattr(judge_rung_walk, "read", lambda *_, f=figure: (f, 3.16))
            assert judge_rung_walk.holdings(cast("Any", picked), mark) is passes, (name, figure)
    assert {judge_rates.ON_BOARD, known_answers.BOOK_NAME} == judge_rung_walk.NO_SETTINGS

    def later(*_: object) -> None:
        raise ValueError("decided on later days")

    monkeypatch.setattr(judge_rung_walk, "read", later)
    with pytest.raises(ValueError, match="later days"):
        judge_rung_walk.holdings(cast("Any", h), mark)
    assert not judge_rung_walk.fitted(market(0, 0.0), mark), "a rule of settings is walked still"


def test_real_and_planted_rules_of_one_setting_take_one_route_and_a_chosen_one_is_still_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A catalogue rule whose row has no range of settings had nothing to choose, so the walk's weak
    figure refuses it no more than a planted book's; one whose row has a range, or a setting out of
    one, is refused under the mark as ever; no reading is refused on either road."""
    book, mark = rulebook.specs(), {"mark": 3.16}
    one = next(name for name, spec in book.items() if not spec.ranges)
    ranged = next(name for name, spec in book.items() if spec.ranges)
    picked = variants.variants(book[ranged])[0].spec.name
    planted = planted_market(3, 1.0)
    for figure in (0.4, 3.15, 3.16, None):
        monkeypatch.setattr(judge_rung_walk, "read", lambda *_, f=figure: (f, 3.16))
        read = None if figure is None else judge_luck.Read(figure, 3.16)
        monkeypatch.setattr(judge_luck, "read", lambda *_, r=read: r)
        for chosen, names in ((False, (one, "g2067")), (True, (ranged, picked))):
            monkeypatch.setattr(judge_final, "_plants", lambda _, c=chosen: c)
            passes = figure is not None and (not chosen or figure >= 3.16)
            assert judge_final.walk_of(planted).passed is passes, (chosen, figure)
            for name in names:
                h = cast("Any", SimpleNamespace(name=name))
                assert judge_rung_walk.holdings(h, mark) is passes, (name, figure)


def test_the_walk_rungs_kept_count_is_made_again_when_code_it_reaches_changes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """RB-931 review: the too-good guard and the markets' maker are in the count's key."""
    lived: list[int] = []
    monkeypatch.setattr(judge_rung_walk, "fitted", lambda *_: _live(lived))
    judge_rung_walk.planted_passes(Store(tmp_path), 1.0)
    for module in (judge_rung_luck, worlds):
        real = inspect.getsource
        monkeypatch.setattr(
            inspect,
            "getsource",
            lambda m, r=real, c=module: r(m) + ("#" if m is c else ""),
        )
        before = len(lived)
        judge_rung_walk.planted_passes(Store(tmp_path), 1.0)
        assert len(lived) == before + 200, module.__name__
        monkeypatch.undo()
        monkeypatch.setattr(judge_rung_walk, "fitted", lambda *_: _live(lived))


def _ruled(
    decided: NDArray[np.int64], closes: NDArray[np.int64], again: judge_strategies.Again | None
) -> Holdings:
    """A rule registered with these decisions, and how it is decided again."""
    judge_strategies.register("searched rule", closes, decided, warm=1, again=again)
    return Holdings("searched rule", closes, ())


def _walked_market(seed: int) -> NDArray[np.int64]:
    """Two funds that move apart and cash that pays nothing, twelve years."""
    rng = np.random.default_rng(seed)
    moves = np.column_stack([rng.normal(0, 0.01, (12 * YEAR, 2)), np.zeros(12 * YEAR)])
    closes = np.rint(1_000_000 * np.exp(np.cumsum(moves, axis=0)))
    return np.asarray(closes, dtype=np.int64)


@pytest.fixture(autouse=True)
def _forgets() -> Iterator[None]:
    """No made-up rule outlives its test."""
    yield
    judge_strategies.REGISTERED.clear()


def test_a_registered_rule_that_peeks_a_day_ahead_is_caught_by_deciding_again_on_cut_prices() -> (
    None
):
    """RB-1059: on 20 markets of 20 a rule that holds the fund rising tomorrow, its stored decisions
    all in order, is refused by name with the day it was caught on; the same rule on yesterday's
    rise is decided alike on every cut and is read. One registered with no way to be asked again,
    a planted book, is read and told so."""
    marks = dict(judge_rung_walk.WALK_MARKS)

    def decide(closes: NDArray[np.int64], ahead: int) -> NDArray[np.int64]:
        rose = np.zeros(len(closes), dtype=bool)
        rises = closes[1:, 0] > closes[:-1, 0]
        if ahead:
            rose[:-1] = rises  #: tomorrow's
        else:
            rose[1:] = rises  #: today's
        out = np.zeros(closes.shape, dtype=np.int64)
        out[:, 0] = np.where(rose, 9_000, 0)
        return out

    def cut(closes: NDArray[np.int64], ahead: int, sessions: int) -> NDArray[np.int64]:
        return decide(closes[:sessions], ahead)

    for seed in range(20):
        closes = _walked_market(seed)
        for ahead in (0, 1):
            again = judge_strategies.Again(partial(cut, closes, ahead))
            h = _ruled(decide(closes, ahead), closes, again)
            if ahead:
                with pytest.raises(
                    ValueError, match="searched rule: holdings by day .* later days"
                ):
                    judge_rung_walk.read(h, marks)
            else:
                assert judge_rung_walk.read(h, marks)[0] is not None, seed
        assert (
            judge_rung_walk.words(h)
            == "walk at its one setting, no other on file, asked for peeking"
        )
    _ruled(decide(closes, 1), closes, None)
    assert judge_rung_walk.words(h).endswith("not asked for peeking")


@pytest.mark.parametrize("rate", [0.1, 0.03, 0.01])
def test_a_rule_that_peeks_and_seldom_buys_is_caught_on_the_days_it_changes_its_mind(
    rate: float,
) -> None:
    """RB-1118: a peek shows only on a cut that ends on a day it bought, and cuts on any day missed
    one that buys 10, 3 or 1 days in 100. The same rule on a rise already seen is never refused."""

    def decide(closes: NDArray[np.int64], least: float, ahead: int, upto: int) -> NDArray[np.int64]:
        rose = np.flatnonzero(closes[1:upto, 0] / closes[: upto - 1, 0] > least) + 1 - ahead
        out = np.zeros((upto, closes.shape[1]), dtype=np.int64)
        out[rose, 0] = 9_000
        return out

    for seed in range(300, 310):
        closes = _walked_market(seed)
        least = float(np.quantile(closes[1:, 0] / closes[:-1, 0], 1 - rate))
        for ahead in (0, 1):
            asked = partial(decide, closes, least, ahead)
            h = _ruled(asked(len(closes)), closes, judge_strategies.Again(asked))
            assert (judge_rung_walk.peeks(h) is not None) is bool(ahead), seed


def _picked(name: str, seed: int, pays: Mapping[str, float]) -> Holdings:
    """A name on 25 years, each setting it was searched over holding a line of its own, a yearly
    Sharpe of `pays` or nothing; the name itself holds its own setting's, or the grid's first."""
    near = judge_again.searched(name)
    edge = np.array([*(pays.get(n, 0.0) for n in near), 0.0]) / np.sqrt(YEAR)
    swing = np.array([0.01] * len(near) + [0.0])
    noise = np.random.default_rng(seed).standard_normal((25 * YEAR, len(edge)))
    closes = np.rint(1e6 * np.exp(np.cumsum(swing * (noise + edge), axis=0))).astype(np.int64)
    held = {n: np.zeros_like(closes) for n in near}
    for line, grid in enumerate(held.values()):
        grid[:, line] = 9_000
    own = held.get(name, next(iter(held.values())))
    again = judge_strategies.Again(lambda k: own[:k], near, held.__getitem__)
    judge_strategies.register(name, closes, own, warm=1, again=again)
    return Holdings(name, closes, ())


def test_a_rule_filed_at_one_setting_stands_or_falls_on_its_own_book_never_its_parents() -> None:
    """RB-1118: a variant filed beside its base was judged on the base's book: a worthless one
    passed on its parent's edge, a true one fell for want of it. Its row says none was chosen."""
    name, marks = "trend_50_200[slow=250]", dict(judge_rung_walk.WALK_MARKS)
    for seed in range(400, 405):
        for pays in (name, "trend_50_200"):
            h = _picked(name, seed, {pays: 1.5})
            assert judge_rung_walk.holdings(h, marks) is (pays == name), (seed, pays)
    assert "at its own setting, one of 5 on file, none chosen" in judge_rung_walk.words(h)


def test_a_grid_of_three_by_three_is_chosen_from_and_not_always_at_its_middle() -> None:
    """RB-1118: only its middle had most neighbours, so nothing was chosen. Now a stretch at its
    corner is walked and passes; a peak alone among settings that lose does not."""
    near, marks = judge_again.searched("cci_trend"), dict(judge_rung_walk.WALK_MARKS)
    middle, corner = max(near, key=lambda n: len(near[n])), next(iter(near))
    assert len(near) == 9 and len(near[middle]) == 4
    for seed, peak in ((500, corner), (501, middle)):
        stretch = _picked("cci_trend", seed, dict.fromkeys((corner, *near[corner]), 1.5))
        assert judge_rung_walk.holdings(stretch, marks), seed
        h = _picked("cci_trend", seed, dict.fromkeys(near, -1.0) | {peak: 1.5})
        assert not judge_rung_walk.holdings(h, marks), (seed, peak)
    assert "chosen again each year from 9 settings" in judge_rung_walk.words(h)


def test_a_walk_asked_again_at_another_mark_answers_at_that_mark() -> None:
    """RB-1118: the answer kept was the first mark's, whatever mark was asked next."""
    h = _picked("trend_50_200", 600, {"trend_50_200": 1.0})
    assert [judge_rung_walk.read(h, {"mark": m})[1] for m in (3.16, 9.0, 3.16)] == [3.16, 9.0, 3.16]


def test_each_year_is_judged_at_the_setting_its_own_past_would_have_chosen() -> None:
    """RB-1059: of five settings in a row, 1 to 3 earn for eight years and lose after; 5 loses, then
    earns from the ninth year on. Judged at setting 5, picked with hindsight, the later years looked
    good. Walked, the first years take setting 2, the middle of the stretch, never 5, till its own
    past would have; its mark is raised by every setting; and a lone peak is not chosen."""
    closes = _walked_market(7)
    n, turn = len(closes), 8 * YEAR
    spell = np.arange(0, n - 21, 20)  #: twenty sessions at a time, so costs do not eat the gain
    ahead = closes[spell + 21, 0] > closes[spell + 1, 0]
    rng = np.random.default_rng(3)
    grids = {}
    for setting, (early, late) in enumerate(
        ((0.75, 0.3), (0.85, 0.3), (0.75, 0.3), (0.5, 0.5), (0.2, 0.95)), start=1
    ):
        right = rng.random(len(spell)) < np.where(spell < turn, early, late)
        grid = np.zeros(closes.shape, dtype=np.int64)
        held = np.repeat(np.where(right, ahead, ~ahead), 20)
        grid[: len(held), 0] = np.where(held, 9_000, 0)
        grids[f"r[n={setting}]"] = grid
    names = tuple(grids)
    near = {a: tuple(names[j] for j in (i - 1, i + 1) if 0 <= j < 5) for i, a in enumerate(names)}
    last = names[-1]
    again = judge_strategies.Again(lambda k: grids[last][:k], near, grids.__getitem__)
    h = _ruled(grids[last], closes, again)
    marks = dict(judge_rung_walk.WALK_MARKS)
    walked, whole = judge_rung_walk.chosen(h, again), h.own_book()[0]
    middle = h.own_book(judge_strategies.as_held(grids[names[1]]))[0]
    first = slice(5 * YEAR + 1, turn)
    assert np.array_equal(walked.returns[first], middle.returns[first])
    part = slice(5 * YEAR, None)
    assert walked.returns[part].mean() < whole.returns[part].mean()
    figure, mark = judge_rung_walk.read(h, marks)
    assert mark == 3.16 and figure is not None
    assert not judge_rung_walk.holdings(h, marks)
    assert "chosen again each year from 5 settings" in judge_rung_walk.words(h)


def test_the_walks_mark_is_the_same_for_one_setting_and_for_a_thousand() -> None:
    """His 28 Dec (O860): the mark rose above 63 settings. The same book, filed beside 999 other
    settings, is read at the same mark, its figure and its answer unmoved."""
    rng, marks = np.random.default_rng(4), dict(judge_rung_walk.WALK_MARKS)
    moves = np.column_stack([rng.normal(0.0008, 0.01, 8 * YEAR), np.zeros(8 * YEAR)])
    closes = np.rint(1_000_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
    grid = np.zeros(closes.shape, dtype=np.int64)
    grid[:, 0] = 9_000
    said = []
    for others in (0, 999):
        near = {n: () for n in ("searched rule", *(f"other {i}" for i in range(others)))}
        h = _ruled(grid, closes, judge_strategies.Again(lambda k: grid[:k], near, lambda _: grid))
        said.append((*judge_rung_walk.read(h, marks), judge_rung_walk.holdings(h, marks)))
    assert said[0] == said[1] and said[0][0] is not None and said[0][1] == 3.16


def test_the_settings_a_rule_was_searched_over_are_its_own_rows_or_the_ones_filed_beside_it() -> (
    None
):
    """A ranged row's settings are its variants, each beside those one step away; a rule with others
    filed beside it as rules is searched over those; a rule of one setting over none. Asked at one
    of them on the funds' own bars it decides as the board has it decide."""
    book = rulebook.specs()
    ranged = next(n for n in judge_catalogue.fed() if n in book and len(book[n].ranges) == 2)
    got = judge_again.searched(ranged)
    assert set(got) == {v.spec.name for v in variants.variants(book[ranged])}
    assert all(1 <= len(beside) <= 4 for beside in got.values())
    assert judge_again.searched(next(iter(got))) == got, "a setting's walk is its row's"
    filed = judge_again.searched("trend_50_200[fast=40]")
    assert len(filed) >= 3 and filed["trend_50_200[fast=40]"] == ("trend_50_200",)
    one = next(n for n, spec in book.items() if not spec.ranges)
    assert judge_again.searched(one) == {} == judge_again.searched("dual momentum")
