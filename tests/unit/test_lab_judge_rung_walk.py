"""The walk-forward rung lets a true edge through at the frozen rate at the luck rung's own mark."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import numpy as np
import pytest

from lab import judge_rates, judge_rung_walk, known_answers
from lab.worlds import SETTINGS, SWING, YEAR, SettingsMarket

YEARS, WORLDS = 25, 200


def market(seed: int, edge: float) -> SettingsMarket:
    """Ten settings over 25 years; settings 4 to 6 each pay a yearly Sharpe of `edge`."""
    mean = np.zeros((SETTINGS, YEARS * YEAR))
    mean[3:6] = edge
    noise = np.random.default_rng(seed).standard_normal(mean.shape)
    return SettingsMarket(SWING * (noise + mean / np.sqrt(YEAR)), (), (), None)


@pytest.fixture
def marks() -> dict[str, float]:
    """The walk rung's frozen mark."""
    return dict(judge_rung_walk.WALK_MARKS)


@pytest.mark.parametrize(("edge", "least", "most"), [(1.0, 165, WORLDS), (0.0, 0, 2)])
def test_the_walk_mark_lets_a_true_edge_through_at_the_frozen_rate_and_no_edge_no_more_than_luck(
    marks: dict[str, float], edge: float, least: int, most: int
) -> None:
    """Over 25 years (20 not chosen on) a true 1.0 passes in 165 of 200 or more and no edge in 2 of
    200 at most (the luck rung's own false passes), at the luck rung's own mark, never lowered:
    the walk is shown every year after the fifth, so a true edge's figure grows with them."""
    assert marks["mark"] == 3.16 and judge_rung_walk.OWN_YEARS == 5
    passed = sum(judge_rung_walk.fitted(market(s, edge), marks) for s in range(WORLDS))
    assert least <= passed <= most, (edge, passed)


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
    assert "not applicable" in judge_rung_walk.told((1,)) and not judge_rung_walk.told((1, 2))
    assert not judge_rung_walk.fitted(market(0, 0.0), mark), "a rule of settings is walked still"
