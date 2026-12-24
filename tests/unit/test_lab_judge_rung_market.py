"""Root-blocker row 417: the market rung asks a strategy's book against its lines at equal risk."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_book, judge_rung_market, judge_strategies
from lab.judge_holdings import Holdings
from lab.judge_rung_market import BATCH_MARK, MARKET_MARKS, holdings, left
from lab.judge_rung_survival import MIN_GAIN
from lab.worlds import YEAR

DAYS = 2500


def _funds(*rises: float) -> tuple[NDArray[np.float64], NDArray[np.int64]]:
    """Funds that move apart, each with its own daily rise, then a cash fund that earns nothing:
    their moves, read back from whole prices, and those prices."""
    rng = np.random.default_rng(506)
    moves = np.stack([*(rng.normal(r, 0.01, DAYS) for r in rises), np.zeros(DAYS)], axis=1)
    closes = np.round(1_000_000 * np.cumprod(1 + moves, axis=0)).astype(np.int64)
    return closes[1:] / closes[:-1] - 1, closes


def _board_says(asked: NDArray[np.int64], closes: NDArray[np.int64]) -> bool:
    """The whole market rung on a rule that asks these holdings, by the board's own path."""
    days = tuple(date(2000, 1, 3) + timedelta(n) for n in range(len(closes)))
    judge_strategies.register("held", closes, asked, warm=1)
    said = holdings(Holdings("held", closes, days), dict(MARKET_MARKS))
    judge_strategies.REGISTERED.clear()
    return said


def test_a_day_in_a_second_fund_or_a_fixed_mix_leaves_a_holder_no_better_than_its_funds() -> None:
    """Shares that rise a little and gold that rises twice as fast, on forty markets. Gold held all
    along, the same with one day's hundredth in the shares, and a fixed fifth in the shares are each
    refused on every one: before, the token day let gold through. A rule that knows which of the two
    does better next month, and holds that one, stands on every one."""
    let = {"gold": 0, "a token day": 0, "a fixed mix": 0, "knows": 0}
    for seed in range(40):
        rng = np.random.default_rng(10_000 + seed)
        moves = np.column_stack(
            [rng.normal(0.0003, 0.01, DAYS), rng.normal(0.0006, 0.01, DAYS), np.full(DAYS, 4e-5)]
        )
        closes = np.rint(1_000_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
        asked = {name: np.zeros(closes.shape, dtype=np.int64) for name in let}
        asked["gold"][:, 1] = asked["a token day"][:, 1] = 9_000
        asked["a token day"][1_000, 0] = 100
        asked["a fixed mix"][:] = (1_800, 7_200, 0)
        month = closes[::21, :2]
        gains = np.vstack([month[1:] / month[:-1], [[1.0, 1.0]]])
        best = np.repeat(gains.argmax(axis=1), 21)[:DAYS]
        asked["knows"][np.arange(DAYS), best] = 9_000
        for name, holds in asked.items():
            let[name] += _board_says(holds, closes)
    assert let == {"gold": 0, "a token day": 0, "a fixed mix": 0, "knows": 40}


def test_one_joint_take_off_refuses_any_fixed_mix_and_passes_a_timer_with_a_gain_of_its_own() -> (
    None
):
    """His 23 Dec (O742): the one proof. What is left after SPY and every fund held, taken off
    together, must stand at the batch mark: a holder of a mix of them has nothing left."""
    rng = np.random.default_rng(5)
    n = 20 * YEAR
    up = (np.arange(n) // 60) % 2 == 0
    spy = rng.normal(0.0004, 0.01, n) + np.where(up, 0.0008, -0.0008)
    other = rng.normal(0.0003, 0.008, n)
    cash = np.zeros(n)
    closes = np.rint(1_000_000 * np.exp(np.cumsum(np.column_stack([spy, other, cash]), axis=0)))
    closes = closes.astype(np.int64)
    days = tuple(date(2000, 1, 3) + timedelta(i) for i in range(n))
    mix = np.zeros(closes.shape, dtype=np.int64)
    mix[:, 0], mix[:, 1] = 3000, 6000
    timer = np.zeros(closes.shape, dtype=np.int64)
    timer[up, 0] = 9000
    marks = dict(MARKET_MARKS)
    for name, weights, passes in (("a mix", mix, False), ("a timer", timer, True)):
        judge_strategies.register(name, closes, weights, warm=1)
        assert holdings(Holdings(name, closes, days), marks) is passes, name
    judge_strategies.REGISTERED.clear()


def test_a_sure_leftover_under_the_yearly_floor_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """The second leg (seed 185): errors far over the mark, the gain a year a hair under."""
    for gain, passes in ((MIN_GAIN - 1e-6, False), (MIN_GAIN, True)):
        monkeypatch.setattr(judge_rung_market, "left", lambda _, g=gain: (9.0, g))
        assert holdings(None, dict(MARKET_MARKS)) is passes  # type: ignore[arg-type]


@pytest.mark.parametrize("rise", [0.3, -0.3])
def test_what_the_funds_did_before_a_rule_could_trade_leaves_the_market_rung_as_it_was(
    rise: float,
) -> None:
    """A warm-up year in which the funds rose or fell 30%: the same figures to the last digit."""
    n, warm = 2000, YEAR + 1
    rng = np.random.default_rng(7)
    moves = np.column_stack([rng.normal(0.0004, 0.01, (n, 3)), np.zeros(n)])
    closes = np.rint(1_000_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
    other = closes.copy()
    ramp = np.exp(np.linspace(0, np.log(1 + rise), warm - 1))[:, None]
    other[: warm - 1, :-1] = np.rint(closes[: warm - 1, :-1] / ramp[::-1])
    asked = np.zeros(closes.shape, dtype=np.int64)
    asked[warm - 1 :, 0] = 9_000
    asked[warm - 1 :: 2, 1] = 500
    days = tuple(date(2000, 1, 3) + timedelta(i) for i in range(n))
    told = []
    for grid in (closes, other):
        judge_strategies.register("late", grid, asked, warm=warm)
        told.append(left(Holdings("late", grid, days)))
    judge_strategies.REGISTERED.clear()
    assert told[0] == told[1] and told[0] is not None


def test_a_rule_that_trades_before_its_warm_up_is_said_to_end_answers_for_those_days_too() -> None:
    """A rule with a gain of its own after the warm-up and a loss of its own inside it: read late
    it would stand; read from the first day it held anything, as it is, it does not."""
    n = 2000
    rng = np.random.default_rng(5)
    moves = np.column_stack([rng.normal(0.0003, 0.01, (n, 2)), np.zeros(n)])
    closes = np.rint(1_000_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
    start = np.arange(0, n - 42, 40)  #: forty days at a time, so costs do not eat the gain
    rose = np.repeat(closes[start + 41, 1] > closes[start + 1, 1], 40)
    ahead = np.zeros(n, dtype=bool)
    ahead[: len(rose)] = rose
    days = tuple(date(2000, 1, 3) + timedelta(i) for i in range(n))
    said = {}
    for name, first in (("early", 20), ("late", YEAR)):
        asked = np.zeros(closes.shape, dtype=np.int64)
        wrong = np.arange(n) < YEAR
        asked[np.where(wrong, ~ahead, ahead) & (np.arange(n) >= first), 1] = 2_000
        asked[wrong & ~ahead & (np.arange(n) >= first), 1] = 9_900  #: the early loss is large
        judge_strategies.register(name, closes, asked)  #: the warm-up all are given: a year
        h = Holdings(name, closes, days)
        said[name] = (
            holdings(h, dict(MARKET_MARKS)),
            left(h),
            judge_rung_market.judged_days(h).start,
        )
    judge_strategies.REGISTERED.clear()
    assert said["early"][2] == 20 and said["late"][0] and not said["early"][0], said


class _Book:
    """A book given by its days alone, beside one fund and cash: what `left` reads of a strategy."""

    warm = 2

    def __init__(self, closes: NDArray[np.int64], returns: NDArray[np.float64]) -> None:
        self.closes, self.returns = closes, returns

    def held(self) -> NDArray[np.int64]:
        held = np.zeros(self.closes.shape, dtype=np.int64)
        held[:, 0] = 5_000
        return held

    def own_book(self) -> tuple[judge_book.Book, int]:
        return judge_book.Book(tuple([1] * len(self.returns)), self.returns), 1


def test_a_ride_sure_but_tiny_is_refused_on_its_computed_gain_and_a_real_gain_stands() -> None:
    """Half the shares with 0.16% a year beside them and next to no swing of its own, as the
    surest of 200 planted rides had (seed 185): far over the mark by its errors, worth nothing."""
    rng = np.random.default_rng(185)
    moves = np.column_stack([rng.normal(0.0003, 0.01, DAYS), np.zeros(DAYS)])
    closes = np.rint(1_000_000 * np.cumprod(1 + moves, axis=0)).astype(np.int64)
    over = np.r_[0.0, closes[1:, 0] / closes[:-1, 0] - 1]
    quiet = rng.normal(0.0, 0.00001, DAYS)
    for a_year, stands in ((0.0016, False), (0.02, True)):
        book = _Book(closes, 0.5 * over + quiet + a_year / YEAR)
        got = left(book)  # type: ignore[arg-type]
        assert got is not None and got[0] > BATCH_MARK, got
        assert got[1] == pytest.approx(a_year, abs=0.0005)
        assert holdings(book, dict(MARKET_MARKS)) is stands, a_year  # type: ignore[arg-type]


def test_every_shape_of_account_is_asked_the_market_rung_from_one_table() -> None:
    """One table of the shapes an account can have, each a plain holder of the funds with nothing
    of its own, on twenty markets where gold falls through the warm-up year and rises after: every
    one refused and its kept figure under the mark it was refused on. Before, a hundredth held on
    one day inside the declared warm-up started the judged days early, so gold's fall before the
    warm-up ended read as dodged and the holder stood (FAILURE_PATTERNS 40). A rule that knows
    which fund does better next month stands, its kept figure over the mark."""
    warm = YEAR + 1
    shapes = ("whole gold", "part gold", "a token day", "a fixed mix", "nearly cash", "warm token")
    let: dict[str, int] = dict.fromkeys((*shapes, "knows"), 0)
    wrong: list[str] = []
    for seed in range(20):
        rng = np.random.default_rng(40_000 + seed)
        gold = np.r_[rng.normal(-0.0015, 0.01, warm), rng.normal(0.0006, 0.01, DAYS - warm)]
        moves = np.column_stack([rng.normal(0.0003, 0.01, DAYS), gold, np.full(DAYS, 4e-5)])
        closes = np.rint(1_000_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
        asked = {name: np.zeros(closes.shape, dtype=np.int64) for name in let}
        after = np.arange(DAYS) >= warm - 1
        asked["whole gold"][after, 1] = asked["a token day"][after, 1] = 9_000
        asked["warm token"][after, 1] = 9_000
        asked["part gold"][after, 1] = 4_000
        asked["a token day"][1_500, 0] = 100
        asked["warm token"][20, 0] = 100  #: a hundredth inside the declared warm-up
        asked["a fixed mix"][after] = (1_800, 7_200, 0)
        asked["nearly cash"][after] = (0, 300, 8_700)
        month = closes[::21, :2]
        gains = np.vstack([month[1:] / month[:-1], [[1.0, 1.0]]])
        best = np.repeat(gains.argmax(axis=1), 21)[:DAYS]
        asked["knows"][np.arange(DAYS)[after], best[after]] = 9_000
        days = tuple(date(2000, 1, 3) + timedelta(n) for n in range(DAYS))
        for name, holds in asked.items():
            judge_strategies.register(name, closes, holds, warm=warm)
            h = Holdings(name, closes, days)
            said, kept = holdings(h, dict(MARKET_MARKS)), left(h)
            judge_strategies.REGISTERED.clear()
            let[name] += said
            over = kept is not None and kept[0] >= BATCH_MARK and kept[1] >= MIN_GAIN
            if over is not said:
                wrong.append(f"{name} seed {seed}: said {said}, kept {kept}")
    assert let == {**dict.fromkeys(shapes, 0), "knows": 20} and not wrong, (let, wrong)
