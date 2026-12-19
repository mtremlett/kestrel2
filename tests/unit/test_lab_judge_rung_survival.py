"""The survival rung's held-together step (PLUMB 12b): strategies held together are cut alike."""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

from lab import judge_book, judge_rung_survival, judge_together

SEED = 7


def _book(days: npt.NDArray[np.float64]) -> judge_book.Book:
    """A planted account: only its daily returns are read."""
    return judge_book.Book((), days)


def test_strategies_held_together_are_cut_alike_inside_the_desks_limit_and_unpaired_days_are_refused(  # noqa: E501 - the check is named by the card
) -> None:
    """Twins, each at its own survival size, are both cut by one part and their joint book is then
    inside the rung's limit with nothing more to cut; two that move opposite keep their sizes; a
    strategy one day short, and one that no cut can fit, are refused by name and given no size."""
    days = np.random.default_rng(SEED).normal(0.0006, 0.01, 2520)
    trend = _book(days)
    alone = judge_rung_survival.named(trend, SEED).size
    assert alone is not None
    twins = judge_rung_survival.held({"trend": trend, "twin": _book(days.copy())}, SEED)
    assert twins.refused == ""
    assert 0 < twins.part < 1
    assert twins.sizes == {"trend": alone * twins.part, "twin": alone * twins.part}
    again = judge_together.together(
        [trend, trend],
        [alone * twins.part] * 2,
        judge_rung_survival.FALL_LIMIT,
        judge_rung_survival.KEPT_SHARE,
        judge_rung_survival.YEARS_LIVED,
        SEED,
    )
    assert again is not None and again.part == 1.0
    mirror = _book(2 * days.mean() - days)
    apart = judge_rung_survival.held({"trend": trend, "mirror": mirror}, SEED)
    mirror_alone = judge_rung_survival.named(mirror, SEED).size
    assert apart.refused == "" and apart.part == 1.0
    assert apart.sizes == {"trend": alone, "mirror": mirror_alone}
    short = judge_rung_survival.held({"trend": trend, "short-by-a-day": _book(days[1:])}, SEED)
    assert short.sizes == {} and "short-by-a-day" in short.refused
    first = judge_rung_survival.held({"short-by-a-day": _book(days[1:]), "trend": trend}, SEED)
    assert first.sizes == {} and "short-by-a-day 2519" in first.refused
    losing = judge_rung_survival.held({"trend": trend, "bleeds": _book(np.full(2520, -0.01))}, SEED)
    assert losing.sizes == {} and "bleeds" in losing.refused


def test_twenty_twin_pairs_held_together_are_each_cut_and_stay_inside_the_limit_on_fresh_histories() -> (  # noqa: E501 - the check is named by the card
    None
):
    """PF76 two strategies each inside the limit broke it together: in 20 of 20 seeded twin pairs,
    each strategy at its own survival size, both are cut by one part below the whole, and their
    joint book at the cut sizes, drawn again on histories the cut was never made on, needs no
    further cut to stay inside the desk's 15% limit."""
    broke = []
    for seed in range(20):
        days = np.random.default_rng(seed).normal(0.0006, 0.01, 2520)
        pair = {"trend": judge_book.Book((), days), "twin": judge_book.Book((), days.copy())}
        held = judge_rung_survival.held(pair, seed)
        assert held.refused == "" and 0 < held.part < 1, (seed, held)
        again = judge_together.together(
            list(pair.values()),
            [held.sizes[name] for name in pair],
            judge_rung_survival.FALL_LIMIT,
            judge_rung_survival.KEPT_SHARE,
            judge_rung_survival.YEARS_LIVED,
            seed + 1000,
        )
        if again is None or again.part < 1:
            broke.append((seed, held.part, again and again.part))
    assert broke == [], f"{20 - len(broke)} of 20 held on fresh histories: {broke}"
