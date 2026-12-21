"""The sums the frozen strategy list shares, each on a planted series with a known answer."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from desk import venues
from lab import search_sums as ss
from lab.judge_strategies import KINDS, Grid

DAYS = venues.sessions("US", date(2022, 11, 7), date(2024, 4, 16))  #: starts and stops mid-month


def _wandering(seed: int) -> Grid:
    """Ten funds' closes, whole pence, wandering at random."""
    steps = np.random.default_rng(seed).normal(0.0003, 0.012, (len(DAYS), KINDS))
    return np.asarray(np.round(1e5 * np.exp(np.cumsum(steps, axis=0))), dtype=np.int64)


def test_a_months_end_is_the_exchanges_last_session_never_the_datas_last_row() -> None:
    """March 2024 ends on Thursday the 28th, Good Friday being shut; data stopping on the 16th of
    April ends no month there, and data stopping on the 28th ends one; a lost end is refused."""
    ends = [d for d, end in zip(DAYS, ss.month_ends(DAYS), strict=True) if end]
    assert len(ends) == 17 and ends[0] == date(2022, 11, 30) and ends[-1] == date(2024, 3, 28)
    assert not ss.month_ends(DAYS)[-1]
    assert ss.month_ends(DAYS[: DAYS.index(date(2024, 3, 28)) + 1])[-1]
    with pytest.raises(ValueError, match="last session 2023-03-31 is not among"):
        ss.month_ends(tuple(d for d in DAYS if d != date(2023, 3, 31)))


def test_a_monthly_choice_is_held_from_one_month_end_to_the_next_and_nothing_before_the_first() -> (
    None
):
    """Asked at month ends from the first day allowed, in order, each answer kept to the next."""
    asked: list[int] = []

    def choose(day: int) -> ss.Shares:
        asked.append(day)
        return np.full(KINDS, float(day))

    held = ss.monthly(DAYS, 30, choose)
    ends = [int(n) for n in np.flatnonzero(ss.month_ends(DAYS)) if n >= 30]
    assert asked == ends and not held[: ends[0]].any()
    assert (held[ends[0] : ends[1]] == ends[0]).all() and (held[ends[-1] :] == ends[-1]).all()


def test_the_ten_month_average_is_the_mean_of_ten_month_end_closes_the_days_own_included() -> None:
    """The closes of ten known month ends by hand; none before there are ten."""
    closes, ends = _wandering(1), np.flatnonzero(ss.month_ends(DAYS))
    got = ss.month_average(closes, DAYS)
    assert np.isnan(got[: ends[9]]).all()
    assert np.array_equal(got[ends[9]], closes[ends[:10]].mean(axis=0))
    assert np.array_equal(got[ends[10] - 1], got[ends[9]])
    assert np.array_equal(got[-1], closes[ends[-10:]].mean(axis=0))


def test_gains_swings_and_fades_give_the_answers_worked_by_hand() -> None:
    """A doubling is a gain of one; +/-1% a day is a sample swing of 1% x sqrt(252 x 12 / 11) over
    twelve days; a value one half-life old counts half; a fade's weights sit where they should."""
    assert ss.gains(np.array([[100], [150], [200]], dtype=np.int64), 2)[2, 0] == 1.0
    moves = np.where(np.arange(13)[:, None] % 2, 0.01, -0.01) * np.array([1.0, -2.0])
    cov = ss.covariance(moves, 12)
    one = 0.01 * np.sqrt(252 * 12 / 11)
    assert np.isnan(cov[11]).all() and np.allclose(ss.swings(cov)[12], [one, 2 * one])
    held = np.tile([0.5, 0.25], (13, 1))  #: opposite and equal: they cancel
    assert ss.mix_swing(held, cov)[12] == pytest.approx(0, abs=1e-9)
    two = ss.fading(np.array([[np.nan], [4.0], [1.0]]), ss.half_life(1))
    assert np.isnan(two[0, 0]) and two[1, 0] == 4 and two[2, 0] == pytest.approx(2.0)
    fade = ss.centre_of_mass(60)
    assert fade / (1 - fade) == pytest.approx(60)
    steady = ss.fading_covariance(np.full((9, 2), 0.01), fade)
    assert np.allclose(steady[1:], 0, atol=1e-12)  #: about its own average, a steady gain is still


def test_the_brake_halves_a_holding_at_a_20_per_cent_swing_and_never_lifts_a_calm_one() -> None:
    """Moves of +/-1.26% a day are a 20% swing, so R10 gives one half; two such funds moving
    together too; a calm fund is left whole; nothing is held before 126 daily changes."""
    moves = np.where(np.arange(400) % 2, 0.0126, -0.0126)
    closes = np.full((400, KINDS), 10**8, dtype=np.int64)
    closes[:, 0] = closes[:, 3] = np.round(1e8 * np.cumprod(1 + moves))
    closes[:, 5] = np.round(1e8 * np.cumprod(1 + moves / 4))
    for asked in ({0: 1.0}, {0: 0.5, 3: 0.5}, {5: 1.0}):
        shares = np.zeros((400, KINDS))
        shares[:, list(asked)] = list(asked.values())
        got, cut = ss.braked(closes, shares), 1.0 if 5 in asked else 0.5
        assert np.allclose(got[126:], shares[126:] * cut, atol=1e-4) and not got[:126].any()


def test_shares_are_rounded_down_to_a_hundredth_of_a_per_cent_and_never_pass_the_whole() -> None:
    """A ninth is 11.11%, 0.57 is not lost to a float; over 100%, under 0, no figure or cash is
    refused."""
    row = np.zeros((1, KINDS))
    row[0, :3] = 1 / 9, 0.57, 0.3
    assert ss.basis_points(row)[0, :4].tolist() == [1111, 5700, 3000, 0]
    for fund, share in ((3, 0.2), (3, -0.1), (3, np.nan), (KINDS - 1, 0.01)):
        bad = row.copy()
        bad[0, fund] = share
        with pytest.raises(ValueError, match="of the account|a share is no figure"):
            ss.basis_points(bad)


def test_later_days_change_no_earlier_sum_wherever_the_data_stops() -> None:
    """Every sum on the days so far, stopping mid-month, on a month's end and a day either side,
    is to the last digit what it is when the later days are there."""
    closes = _wandering(2)

    def every(n: int) -> list[ss.Shares]:
        mine, days = closes[:n], DAYS[:n]
        moves, average = ss.gains(mine, 1), ss.month_average(mine, days)
        up = np.where(mine > average, 0.1, 0.0)
        return [
            ss.month_ends(days).astype(float),
            ss.monthly(days, 40, lambda day: up[day]),
            average,
            ss.gains(mine, 63),
            ss.covariance(moves, 11),
            ss.fading_covariance(moves, ss.centre_of_mass(60)),
            ss.braked(mine, np.full(mine.shape, 0.1)),
        ]

    whole, end = every(len(DAYS)), DAYS.index(date(2023, 12, 29))
    for stop in (70, 211, end - 5, end, end + 1, end + 2, len(DAYS) - 1):
        for cut, full in zip(every(stop), whole, strict=True):
            assert np.array_equal(cut, full[:stop], equal_nan=True), stop
