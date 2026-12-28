"""The walk-forward rung lets a true edge through at the frozen rate at the luck rung's own mark."""

from __future__ import annotations

import inspect
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from lab import (
    judge_again,
    judge_board,
    judge_catalogue,
    judge_final,
    judge_luck,
    judge_rates,
    judge_rung_luck,
    judge_rung_walk,
    known_answers,
    rulebook,
    variants,
    worlds,
)
from lab.judge_kept import Store
from lab.judge_planted import planted_market

market = judge_rung_walk.planted_market


def _live(lived: list[int]) -> bool:
    lived.append(1)
    return True


@pytest.mark.parametrize(("edge", "least", "most"), [(1.0, 165, 200), (0.0, 0, 2)])
def test_the_walk_mark_lets_a_true_edge_through_at_the_frozen_rate_and_no_edge_no_more_than_luck(
    edge: float, least: int, most: int
) -> None:
    """Over 25 years (20 not chosen on) a true 1.0 passes in 165 of 200 or more and no edge in 2 of
    200 at most (the luck rung's own false passes), at the luck rung's own mark, never lowered:
    the walk is shown every year after the fifth, so a true edge's figure grows with them."""
    assert dict(judge_rung_walk.WALK_MARKS)["mark"] == 3.16 and judge_rung_walk.OWN_YEARS == 5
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
